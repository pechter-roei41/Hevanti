"""The replaceable program of the spike app. Each run does one thing: main.py <out folder> <mode> [args].
It writes log.txt as it goes (so a run that hangs shows where) and result.json at the end."""
import ctypes
import faulthandler
import hashlib
import json
import os
import pathlib
import sys
import threading
import time
import traceback

OUT = pathlib.Path(sys.argv[1])
MODE = sys.argv[2]
ARGS = sys.argv[3:]
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "pid").write_text(str(os.getpid()))
T0 = time.time()
STACKS = open(OUT / "stacks.txt", "w")
if MODE != "panel":
    faulthandler.dump_traceback_later(25, file=STACKS)   # where a run that hangs is stuck
VERSION = (pathlib.Path(__file__).parent / "version.txt").read_text().strip()


def log(*a):
    with open(OUT / "log.txt", "a", encoding="utf-8") as f:
        f.write(f"{time.time() - T0:7.2f} " + " ".join(map(str, a)) + "\n")


def finish(**r):
    r.update(mode=MODE, content_version=VERSION, seconds=round(time.time() - T0, 2))
    tmp = OUT / "result.tmp"
    tmp.write_text(json.dumps(r, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    tmp.replace(OUT / "result.json")
    log("finished")
    os._exit(0)


def permissions():
    """What macOS says about this app, without opening any prompt (0 allowed, 1 refused, 2 not asked yet)."""
    import Quartz
    cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
    cf.CFStringCreateWithCString.restype = ctypes.c_void_p
    tcc = ctypes.CDLL("/System/Library/PrivateFrameworks/TCC.framework/TCC")
    tcc.TCCAccessPreflight.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    tcc.TCCAccessPreflight.restype = ctypes.c_int
    out = {"screen": bool(Quartz.CGPreflightScreenCaptureAccess())}
    for short, name in (("screen_tcc", "kTCCServiceScreenCapture"), ("audio_tcc", "kTCCServiceAudioCapture")):
        out[short] = tcc.TCCAccessPreflight(cf.CFStringCreateWithCString(None, name.encode(), 0x08000100), None)
    return out


def ask(call, wait=40):
    """A ScreenCaptureKit call with a completion handler, waited for here."""
    box, done = [], threading.Event()

    def handler(value, error):
        box.append((value, error))
        done.set()
    call(handler)
    if not done.wait(wait):
        raise TimeoutError("no answer from ScreenCaptureKit")
    value, error = box[0]
    if error is not None:
        raise RuntimeError(str(error))
    return value


def shareable():
    import ScreenCaptureKit as SCK
    return ask(lambda h: SCK.SCShareableContent.getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(
        True, False, h))


def save_png(image, path):
    import Quartz
    from Foundation import NSURL
    dest = Quartz.CGImageDestinationCreateWithURL(NSURL.fileURLWithPath_(str(path)), "public.png", 1, None)
    Quartz.CGImageDestinationAddImage(dest, image, None)
    return bool(Quartz.CGImageDestinationFinalize(dest))


def shot():
    import AppKit
    import Quartz
    import ScreenCaptureKit as SCK
    AppKit.NSApplication.sharedApplication()
    perm = permissions()
    log("permissions", perm)
    content = shareable()
    titles = [str(w.title()) for w in content.windows() if w.title()]
    log("windows", titles)
    window = next((w for w in content.windows() if "Hevanti spike slide" in str(w.title() or "")), None)
    if window is None:
        finish(ok=False, why="slide window not found", permissions=perm, titles=titles)
    conf = SCK.SCStreamConfiguration.alloc().init()
    conf.setWidth_(int(window.frame().size.width))
    conf.setHeight_(int(window.frame().size.height))
    conf.setShowsCursor_(False)
    flt = SCK.SCContentFilter.alloc().initWithDesktopIndependentWindow_(window)
    log("capturing")
    image = ask(lambda h: SCK.SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_(flt, conf, h))
    saved = save_png(image, OUT / "window.png")
    finish(ok=saved, permissions=perm, size=[Quartz.CGImageGetWidth(image), Quartz.CGImageGetHeight(image)])


def legacy_shot():
    """The old call that mss uses, for comparison."""
    import AppKit
    import Quartz
    AppKit.NSApplication.sharedApplication()
    log("calling CGWindowListCreateImage")
    image = Quartz.CGWindowListCreateImage(Quartz.CGRectInfinite, Quartz.kCGWindowListOptionOnScreenOnly, 0, 0)
    finish(ok=bool(image) and save_png(image, OUT / "legacy.png"))


def judge(samples, rate):
    """Is the known sound (700 and 1100 Hz in turns) in what was recorded?"""
    import numpy as np
    x = np.asarray(samples, dtype="float64")
    if len(x) < rate:
        return {"ok": False, "why": "less than a second of sound", "samples": len(x)}
    rms = float(np.sqrt(np.mean(x * x)))
    power = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    freq = np.fft.rfftfreq(len(x), 1 / rate)
    total = float(power[freq > 50].sum()) or 1e-30
    share = {str(f): round(float(power[abs(freq - f) < 15].sum()) / total, 3) for f in (700, 1100)}
    return {"ok": rms > 0.001 and min(share.values()) > 0.2, "rms": round(rms, 5), "share_of_energy": share,
            "all_zero": bool(np.all(x == 0)), "seconds_recorded": round(len(x) / rate, 2)}


def write_wav(path, samples, rate):
    import numpy as np
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(rate))
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


def tap():
    import numpy as np
    import catap
    perm = permissions()
    log("permissions", perm)
    chunks, info = [], {}

    def on_buffer(b):
        if not info:
            info.update(rate=b.format.sample_rate, channels=b.format.num_channels, float=b.format.is_float,
                        bits=b.format.bits_per_sample)
        chunks.append(bytes(b.data))
    session = catap.record_system_audio(on_buffer=on_buffer)
    log("starting the tap")
    session.start()
    log("started")
    time.sleep(5)
    log("stopping, buffers:", len(chunks))
    session.stop()
    log("stopped", info)
    if not chunks:
        finish(ok=False, why="no buffers", permissions=perm)
    kind = "<f4" if info["float"] else "<i2"
    x = np.frombuffer(b"".join(chunks), kind).astype("float32").reshape(-1, info["channels"])[:, 0]
    if not info["float"]:
        x = x / 32768
    write_wav(OUT / "recorded.wav", x, info["rate"])
    finish(permissions=perm, format=info, **judge(x, info["rate"]))


def sck_audio():
    import AppKit
    import CoreMedia
    import libdispatch
    import numpy as np
    import objc
    import ScreenCaptureKit as SCK
    AppKit.NSApplication.sharedApplication()
    perm = permissions()
    log("permissions", perm)
    chunks = []

    class Output(AppKit.NSObject, protocols=[objc.protocolNamed("SCStreamOutput")]):
        def stream_didOutputSampleBuffer_ofType_(self, stream, sample, kind):
            if kind != SCK.SCStreamOutputTypeAudio:
                return
            block = CoreMedia.CMSampleBufferGetDataBuffer(sample)
            n = CoreMedia.CMBlockBufferGetDataLength(block)
            status, data = CoreMedia.CMBlockBufferCopyDataBytes(block, 0, n, None)
            if status == 0:
                chunks.append(bytes(data))

    display = shareable().displays()[0]
    conf = SCK.SCStreamConfiguration.alloc().init()
    conf.setCapturesAudio_(True)
    conf.setSampleRate_(48000)
    conf.setChannelCount_(1)
    conf.setWidth_(64)
    conf.setHeight_(64)
    flt = SCK.SCContentFilter.alloc().initWithDisplay_excludingWindows_(display, [])
    stream = SCK.SCStream.alloc().initWithFilter_configuration_delegate_(flt, conf, None)
    out = Output.alloc().init()
    queue = libdispatch.dispatch_queue_create(b"spike.audio", None)
    ok, error = stream.addStreamOutput_type_sampleHandlerQueue_error_(out, SCK.SCStreamOutputTypeAudio, queue, None)
    log("output added", ok, error)
    failed, done = [], threading.Event()

    def begun(error):   # (must return nothing: a value here ends the program)
        if error:
            failed.append(str(error))
        done.set()
    stream.startCaptureWithCompletionHandler_(begun)
    if not done.wait(30):
        finish(ok=False, why="the stream did not start", permissions=perm)
    if failed:
        finish(ok=False, why=failed[0], permissions=perm)
    log("started")
    time.sleep(5)
    log("buffers:", len(chunks))
    x = np.frombuffer(b"".join(chunks), "<f4")
    if len(x):
        write_wav(OUT / "recorded.wav", x, 48000)
    finish(permissions=perm, **judge(x, 48000))


def keychain():
    import Security as S
    base = {S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrService: "Hevanti Spike", S.kSecAttrAccount: "test"}
    what = ARGS[0]
    if what == "save":
        secret = os.urandom(24).hex().encode()
        S.SecItemDelete(base)
        status, _ = S.SecItemAdd({**base, S.kSecValueData: secret}, None)
        finish(ok=status == 0, status=status, digest=hashlib.sha256(secret).hexdigest())
    if what == "read":
        status, data = S.SecItemCopyMatching({**base, S.kSecReturnData: True, S.kSecMatchLimit: S.kSecMatchLimitOne}, None)
        finish(ok=status == 0, status=status, digest=hashlib.sha256(bytes(data)).hexdigest() if status == 0 else None)
    status = S.SecItemDelete(base)
    again, _ = S.SecItemCopyMatching({**base, S.kSecReturnData: True}, None)
    finish(ok=status == 0 and again == S.errSecItemNotFound, status=status, status_after=again)


def stt():
    import resource
    import wave
    import numpy as np
    from pywhispercpp.model import Model
    model, sound, gpu = ARGS[0], ARGS[1], ARGS[2] == "gpu"
    with wave.open(sound) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype("float32") / 32768
    log("loading, gpu =", gpu)
    t = time.time()
    m = Model(model, context_params={"use_gpu": gpu, "flash_attn": True}, redirect_whispercpp_logs_to=str(OUT / "whisper.txt"),
              language="he", print_progress=False, n_threads=os.cpu_count())
    load = time.time() - t
    log("loaded")
    t = time.time()
    text = " ".join(s.text for s in m.transcribe(x))
    run = time.time() - t
    finish(ok=bool(text), text=text, load_s=round(load, 2), transcribe_s=round(run, 2), audio_s=round(len(x) / 16000, 2),
           peak_memory_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6), cores=os.cpu_count())


PANEL_HTML = """<!doctype html><html lang=he dir=rtl><meta charset=utf-8><style>
body{margin:0;padding:18px;font:16px -apple-system;background:#fff;color:#222}input{width:92%;font:16px -apple-system;padding:8px}
</style><b>הבנתי: חלון צף לניסיון</b><p>אפשר לשאול על מה שנאמר עכשיו.</p><input id=q autofocus></html>"""


def panel():
    """Waits hidden. Opens on the global shortcut (Ctrl+Option+Q), or when a file named show / hide appears in the out folder."""
    import AppKit
    import objc
    import WebKit
    from Foundation import NSMakeRect, NSObject, NSTimer
    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)

    class Panel(AppKit.NSPanel):
        def canBecomeKeyWindow(self):
            return True

    style = (AppKit.NSWindowStyleMaskTitled | AppKit.NSWindowStyleMaskClosable | AppKit.NSWindowStyleMaskNonactivatingPanel)
    win = Panel.alloc().initWithContentRect_styleMask_backing_defer_(NSMakeRect(80, 160, 380, 260), style,
                                                                    AppKit.NSBackingStoreBuffered, False)
    win.setTitle_("Hevanti Spike Panel")
    win.setLevel_(AppKit.NSStatusWindowLevel)
    win.setHidesOnDeactivate_(False)
    win.setReleasedWhenClosed_(False)
    win.setCollectionBehavior_((1 << 0) | (1 << 4) | (1 << 8) | (1 << 18))  # all spaces, stationary, full-screen auxiliary, all apps
    root = win.contentView()
    # "early": the page is made while the window is hidden, as a warm start would. "late": only once the window is on the screen.
    late = "late" in ARGS
    # To find out why macOS 27 shows the page blank: an ordinary window of an ordinary app, the page as the window's whole content,
    # and a size change after the window is shown
    plain, whole, nudge = "plain" in ARGS, "whole" in ARGS, "nudge" in ARGS
    if plain:
        app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyRegular)
        win = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(80, 160, 380, 260), AppKit.NSWindowStyleMaskTitled | AppKit.NSWindowStyleMaskClosable,
            AppKit.NSBackingStoreBuffered, False)
        win.setTitle_("Hevanti Spike Panel")
        win.setReleasedWhenClosed_(False)
        root = win.contentView()
    html = PANEL_HTML.replace("<p>", "<p>page text ") if plain or whole or nudge else PANEL_HTML
    webs = []

    def make_web():
        view = WebKit.WKWebView.alloc().initWithFrame_(NSMakeRect(0, 0, 380, 220))
        view.loadHTMLString_baseURL_(html, None)
        if whole:
            win.setContentView_(view)
        else:
            root.addSubview_(view)
        webs.append(view)
    if not late:
        make_web()

    def look(n):
        """What the page itself says, and its own picture: apart from what the screen shows."""
        web = webs[0]
        web.evaluateJavaScript_completionHandler_(
            "JSON.stringify([document.readyState,document.visibilityState,document.hasFocus(),(document.getElementById('q')||{}).value])",
            lambda v, e: log("page says", v, e))

        def taken(image, error):
            log("page picture", bool(image), error)
            if image:
                image.TIFFRepresentation().writeToFile_atomically_(str(OUT / f"page-{n}.tiff"), True)
        web.takeSnapshotWithConfiguration_completionHandler_(None, taken)
    band = AppKit.NSBox.alloc().initWithFrame_(NSMakeRect(0, 220, 380, 40))   # the colour the check looks for
    band.setBoxType_(AppKit.NSBoxCustom)
    band.setBorderWidth_(0)
    band.setFillColor_(AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(1, 0, 0.8, 1))
    if not whole:
        root.addSubview_(band)

    def show(why):
        log("show:", why)
        win.makeKeyAndOrderFront_(None)
        win.orderFrontRegardless()
        if plain:
            app.activateIgnoringOtherApps_(True)
        if not webs:
            make_web()
        win.makeFirstResponder_(webs[0])
        webs[0].evaluateJavaScript_completionHandler_("document.getElementById('q') && document.getElementById('q').focus()", None)
        if nudge:
            webs[0].setFrame_(NSMakeRect(0, 0, 379, 219))
            webs[0].setNeedsDisplay_(True)

    # The shortcut: the old Carbon call, which needs no permission from the student
    carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")

    class Spec(ctypes.Structure):
        _fields_ = [("cls", ctypes.c_uint32), ("kind", ctypes.c_uint32)]

    class HotKeyID(ctypes.Structure):
        _fields_ = [("sig", ctypes.c_uint32), ("id", ctypes.c_uint32)]
    HANDLER = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)

    @HANDLER
    def pressed(_call, _event, _data):
        show("shortcut")
        return 0
    carbon.GetApplicationEventTarget.restype = ctypes.c_void_p
    target = ctypes.c_void_p(carbon.GetApplicationEventTarget())
    carbon.InstallEventHandler.argtypes = [ctypes.c_void_p, HANDLER, ctypes.c_ulong, ctypes.POINTER(Spec), ctypes.c_void_p,
                                           ctypes.c_void_p]
    carbon.RegisterEventHotKey.argtypes = [ctypes.c_uint32, ctypes.c_uint32, HotKeyID, ctypes.c_void_p, ctypes.c_uint32,
                                           ctypes.POINTER(ctypes.c_void_p)]
    spec, ref = Spec(0x6B657962, 5), ctypes.c_void_p()   # 'keyb', kEventHotKeyPressed
    a = carbon.InstallEventHandler(target, pressed, 1, ctypes.byref(spec), None, None)
    b = carbon.RegisterEventHotKey(12, 0x1000 | 0x0800, HotKeyID(0x48565450, 1), target, 0, ctypes.byref(ref))   # Q, Ctrl+Option
    log("shortcut registered:", a, b)

    class Watch(NSObject):
        def tick_(self, _timer):
            for name in ("show", "hide", "look", "quit"):
                f = OUT / name
                if f.exists():
                    f.unlink()
                    if name == "show":
                        show("asked")
                    elif name == "look":
                        look(int(time.time() - T0))
                    elif name == "hide":
                        log("hide")
                        win.orderOut_(None)
                    else:
                        finish(ok=True, handler=a, hotkey=b)
    watch = Watch.alloc().init()
    NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(0.2, watch, objc.selector(watch.tick_, signature=b"v@:@"),
                                                                             None, True)
    (OUT / "ready").write_text("1")
    log("ready")
    app.run()


def hello():
    finish(ok=True, executable=sys.executable, python=sys.version, permissions=permissions())


try:
    log("mode", MODE, "content", VERSION)
    {"hello": hello, "shot": shot, "legacy": legacy_shot, "tap": tap, "sckaudio": sck_audio, "keychain": keychain, "stt": stt,
     "panel": panel}[MODE]()
except BaseException as e:  # noqa: BLE001 - the driver reads the reason from the file
    log(traceback.format_exc())
    finish(ok=False, why=f"{type(e).__name__}: {e}")
