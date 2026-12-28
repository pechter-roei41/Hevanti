# -*- coding: utf-8 -*-
# הבנתי (Hevanti) - the Mac side. Copyright (c) 2026 Hevanti. MIT License, see LICENSE.txt
"""Everything that only a Mac does (Apple silicon, macOS 15 and up). live_transcribe.py loads this file on a Mac only, as MAC, and
where Windows' own code cannot work it has a short branch to a function here. The Windows packages do not carry this file.

`L` is live_transcribe itself (set at the end of its own loading): the settings, the log, the app."""
import os
import subprocess
import sys
import threading
import time

L = None   # live_transcribe, once it has loaded


def bind(module):
    global L
    L = module


# ---------- folders, settings, console ----------
def setup_env():
    """Hevanti keeps its own files under %LOCALAPPDATA%\\Hevanti and finds Claude's settings under %APPDATA%. On a Mac both are
    ~/Library/Application Support (Claude for Mac keeps its settings there too). A test that sets its own folders keeps them."""
    support = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    os.environ.setdefault("LOCALAPPDATA", support)
    os.environ.setdefault("APPDATA", support)
    if os.environ.get("USER"):
        os.environ.setdefault("USERNAME", os.environ["USER"])   # (taken out of a problem report: scrub_user)


def installed():
    """True when Hevanti runs inside its own .app (the shell says so): the lectures then go to Documents, not next to the program."""
    return os.environ.get("HEVANTI_MAC_APP") == "1"


def model_dir():
    d = os.path.join(os.environ["LOCALAPPDATA"], "Hevanti", "models")
    os.makedirs(d, exist_ok=True)
    return d


def hide_file(path):
    """Hidden in Finder; it can still be opened and written like any other file."""
    import stat
    try:
        os.chflags(str(path), os.stat(path).st_flags | stat.UF_HIDDEN)
    except OSError:
        pass


def same_folder(a, b):
    """One folder under two names: a Mac's disk ignores upper and lower case, like Windows, but os.path.normcase knows only Windows."""
    try:
        return os.path.samefile(a, b)
    except OSError:   # (one of them is not there)
        return False


def to_trash(path):
    """Move a folder to the Mac's Trash. True when it is there."""
    from Foundation import NSURL, NSFileManager
    ok, _where, _error = NSFileManager.defaultManager().trashItemAtURL_resultingItemURL_error_(NSURL.fileURLWithPath_(path), None, None)
    return bool(ok) and not os.path.exists(path)


def wait_key():
    """Only when Hevanti was started from a terminal: the app itself has no black window to keep open."""
    if sys.stdin is not None and sys.stdin.isatty():
        input()


def open_path(path):
    subprocess.run(["open", path], check=True, timeout=20)


PICK_SCRIPT = ('activate\n'
               'POSIX path of (choose file with prompt "בחירת הקלטה" of type {"public.movie", "public.audio", "public.data"})')


def pick_file():
    """The Mac's own "open file" window. The chosen path, or "" (cancelled)."""
    r = subprocess.run(["osascript", "-e", PICK_SCRIPT], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (r.stdout or "").strip()


def _sysctl(name):
    try:
        r = subprocess.run(["/usr/sbin/sysctl", "-n", name], capture_output=True, text=True, timeout=5)
        return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def ram_gb():
    n = _sysctl("hw.memsize")
    return round(int(n) / 2 ** 30) if n.isdigit() else None


def cpu_name():
    return _sysctl("machdep.cpu.brand_string")   # "Apple M1"


def cloud_folders():
    """[(label, folder)] of Google Drive and OneDrive: a Mac keeps them all in ~/Library/CloudStorage."""
    root = os.path.join(os.path.expanduser("~"), "Library", "CloudStorage")
    out = []
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return out
    for n in names:
        p = os.path.join(root, n)
        if n.startswith("GoogleDrive-"):
            for my in ("My Drive", "האחסון שלי"):
                if os.path.isdir(os.path.join(p, my)):
                    out.append(("Google Drive", os.path.join(p, my)))
        elif n.startswith("OneDrive") and os.path.isdir(p):
            out.append(("OneDrive", p))
    return sorted(out, key=lambda x: x[0] != "Google Drive")


_LOCK = []   # the open lock file: held for as long as Hevanti runs, and let go by the Mac however Hevanti ends


def another_running():
    import fcntl
    if os.environ.get("BZM_FAKE_RUNNING") == "1":   # tests
        return True
    folder = os.path.join(os.environ["LOCALAPPDATA"], "Hevanti")
    os.makedirs(folder, exist_ok=True)
    f = open(os.path.join(folder, "running.lock"), "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return True
    _LOCK.append(f)
    return False


# ---------- the key: encrypted, as on Windows ----------
# Windows' DPAPI encrypts with a secret that only this user's Windows holds. Here that secret is 32 random bytes in the Mac's keychain,
# and the settings file holds the key encrypted with it (AES-256, and an HMAC that refuses a changed text), both from Apple's own library.
# So settings.json, its copies and every check on them work as on Windows, and a copy of the file on another computer opens nothing.
_SECRET = {}
_NOT_FOUND, _DUPLICATE = -25300, -25299   # errSecItemNotFound, errSecDuplicateItem


def _keychain_item():
    import Security as S
    return S, {S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrAccount: "settings",
               S.kSecAttrService: "Hevanti (test)" if os.environ.get("BZM_DATA_DIR") else "Hevanti"}


def _secret(create):
    """The 32 bytes from the keychain; made once, only when there are none. A keychain that refuses is an error, never "none"."""
    if "key" in _SECRET:
        return _SECRET["key"]
    S, item = _keychain_item()

    def look():
        status, data = S.SecItemCopyMatching({**item, S.kSecReturnData: True, S.kSecMatchLimit: S.kSecMatchLimitOne}, None)
        return status, bytes(data) if status == 0 else b""
    status, key = look()
    if status == _NOT_FOUND and create:
        added, _ = S.SecItemAdd({**item, S.kSecAttrLabel: "Hevanti", S.kSecValueData: os.urandom(32)}, None)
        if added not in (0, _DUPLICATE):
            raise OSError(f"keychain: {added}")
        status, key = look()   # (what the keychain really holds, not what was sent to it)
    if status != 0 or len(key) != 32:
        raise OSError(f"keychain: {status}")
    _SECRET["key"] = key
    return key


def _aes(data, key, iv, encrypt):
    import ctypes
    lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    size = ctypes.c_size_t
    lib.CCCrypt.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_char_p, size, ctypes.c_char_p, ctypes.c_char_p, size,
                            ctypes.c_void_p, size, ctypes.POINTER(size)]
    out, n = ctypes.create_string_buffer(len(data) + 16), size()
    if lib.CCCrypt(0 if encrypt else 1, 0, 1, key, len(key), iv, data, len(data), out, len(out), ctypes.byref(n)):   # AES, CBC with PKCS7 padding
        raise OSError("CCCrypt")
    return out.raw[:n.value]


def protect(data, on):
    """Encrypt (on) or decrypt bytes, for this user on this Mac only. OSError when it cannot be done."""
    import hashlib
    import hmac
    key = _secret(create=on)
    for_text, for_seal = (hmac.new(key, b, hashlib.sha256).digest() for b in (b"text", b"seal"))
    if on:
        iv = os.urandom(16)
        body = iv + _aes(data, for_text, iv, True)
        return body + hmac.new(for_seal, body, hashlib.sha256).digest()
    body, seal = data[:-32], data[-32:]
    if len(body) < 32 or not hmac.compare_digest(seal, hmac.new(for_seal, body, hashlib.sha256).digest()):
        raise OSError("not encrypted on this Mac")
    return _aes(body[16:], for_text, body[:16], False)


def forget_secret():
    """Hevanti is removed: its secret leaves the keychain, and whatever was encrypted with it can never be read again."""
    _SECRET.clear()
    S, item = _keychain_item()
    return S.SecItemDelete(item) in (0, _NOT_FOUND)


# ---------- sound: a Core Audio tap ----------
# macOS gives an app a copy of what the other apps play (a "process tap", through the catap package), after the student allows it once.
# Only what the computer plays: a tap has no microphone in it. The tap takes the sound before the volume of the speakers, so a muted Mac
# is still heard. When the student did not allow it macOS gives no error, only zeros: that is what no_sound() looks for.
SOUND = {"heard": False}   # has this lecture heard anything but zeros?
TAP_FRAMES = 2048          # collected to pieces of this size, like Windows' buffers (the queue's ceiling counts pieces)
TAP_IDLE_S = 1.0           # exact zeros for longer than this are not passed on: Windows sends nothing when nothing plays, and the live loop relies on it
NO_SOUND_NOTICE = ("לא מגיע להבנתי שום קול מהמחשב. כנראה חסר אישור: הגדרות המערכת, פרטיות ואבטחה, הקלטת מסך ושמע "
                   "(Screen & System Audio Recording), ולהדליק ליד הבנתי.")
NO_SOUND_NOTE = "לא מגיע קול מהמחשב: כנראה חסר אישור"
PLAYERS = ("com.apple.webkit", "com.apple.safari", "com.google.chrome", "com.microsoft.edgemac", "org.mozilla.", "com.brave.", "company.thebrowser",
           "com.operasoftware", "com.vivaldi", "com.apple.quicktime", "com.apple.tv", "com.apple.music", "com.apple.podcasts", "org.videolan.")


def _playing():
    """The other apps that hold the speakers open right now: [bundle id or name]."""
    import catap
    return [str(p.bundle_id or p.name or "").lower() for p in catap.list_audio_processes() if p.is_outputting and p.pid != os.getpid()]


def sound_allowed():
    """True / False: may Hevanti hear the computer's sound; None when macOS cannot tell (not asked yet). Only asks, never opens a question."""
    try:
        import ctypes
        cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        cf.CFStringCreateWithCString.argtypes, cf.CFStringCreateWithCString.restype = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32], ctypes.c_void_p
        cf.CFRelease.argtypes = [ctypes.c_void_p]
        tcc = ctypes.CDLL("/System/Library/PrivateFrameworks/TCC.framework/TCC")
        tcc.TCCAccessPreflight.argtypes, tcc.TCCAccessPreflight.restype = [ctypes.c_void_p, ctypes.c_void_p], ctypes.c_int
        name = cf.CFStringCreateWithCString(None, b"kTCCServiceAudioCapture", 0x08000100)
        try:
            return {0: True, 1: False}.get(tcc.TCCAccessPreflight(name, None))
        finally:
            cf.CFRelease(name)
    except Exception:
        return None


def no_sound():
    """True when nothing but zeros has come although something plays: the permission is probably missing. False when all is well."""
    if SOUND["heard"]:
        return False
    allowed = sound_allowed()
    if allowed is not None:
        return not allowed
    try:
        return bool(_playing())
    except Exception:
        return None


def media_status():
    """"Playing" when a browser or a player holds the speakers open, else None (a meeting app holds them open all along, so it says nothing)."""
    try:
        return "Playing" if any(p.startswith(PLAYERS) for p in _playing()) else None
    except Exception:
        return None


class DefaultSpeakers:
    """The Mac's default output, as on Windows: a change is noticed within a second and the tap is opened again."""

    def __init__(self):
        self.ok = self.current() is not None

    def current(self):
        try:
            from catap.bindings import _coreaudio as ca
            device = int.from_bytes(ca.get_property_bytes(ca.kAudioObjectSystemObject, int.from_bytes(b"dOut", "big")), sys.byteorder)
            return ca.get_property_cfstring(device, int.from_bytes(b"uid ", "big")) if device else None
        except Exception:
            return None

    def name(self):
        try:
            import catap
            return next((d.name for d in catap.list_audio_devices() if d.is_default_output), None)
        except Exception:
            return None

    def silenced(self):
        return no_sound()


class AudioInput:
    """What the computer plays, in the same shape as on Windows: (generation, time, int16 interleaved bytes) in the queue."""

    def __init__(self, q):
        self.q = q
        self.gen = 0
        self.session = None
        self.sr = self.ch = None
        self.name = None
        self.opened_at = 0.0
        SOUND["heard"] = False

    def open(self):
        self.close()
        import catap
        import numpy as np
        self.gen += 1
        gen, q, waiting, ready, zeros = self.gen, self.q, [], [0], [0]
        form = {}
        first = threading.Event()

        def on_buffer(b):
            f = b.format
            if not form:
                form.update(sr=int(round(f.sample_rate)), ch=f.num_channels)
                first.set()
            x = np.frombuffer(b.data, {("float", 32): "<f4", ("float", 64): "<f8", ("signed_integer", 16): "<i2", ("signed_integer", 32): "<i4"}[
                (f.sample_type, f.bits_per_sample)])
            if x.any():
                zeros[0] = 0
                SOUND["heard"] = True
            else:
                zeros[0] += b.frame_count
                if zeros[0] > TAP_IDLE_S * f.sample_rate:
                    waiting.clear()
                    ready[0] = 0
                    return
            if x.dtype.kind == "f":
                x = (np.clip(x, -1.0, 1.0) * 32767).astype("<i2")
            elif x.dtype != np.dtype("<i2"):
                x = (x >> 16).astype("<i2")
            waiting.append(x.tobytes())
            ready[0] += b.frame_count
            if ready[0] >= TAP_FRAMES:
                q.put((gen, time.time(), b"".join(waiting)))
                waiting.clear()
                ready[0] = 0
        session = catap.record_system_audio(on_buffer=on_buffer)
        try:
            session.start()
            if not first.wait(10):   # (the rate and the channels come with the first buffer; zeros come also when nothing plays)
                raise OSError("the tap gives no buffers")
        except BaseException:
            _quietly(session.close)
            raise
        self.session, self.sr, self.ch = session, form["sr"], form["ch"]
        self.name = DefaultSpeakers().name() or "Mac"
        self.opened_at = time.time()

    def alive(self):
        try:
            return self.session is not None and self.session.is_recording and not self.session.capture_failed
        except Exception:
            return False

    def close(self):
        s, self.session = self.session, None
        if s is not None:
            _quietly(s.close)


def _quietly(fn):
    try:
        fn()
    except Exception:
        pass


# ---------- transcription: whisper.cpp (Apple's GPU, or the processor), with the same two models in its own file format ----------
MODEL_NAMES = {"he": "ivrit-ai/whisper-large-v3-turbo-ggml", "en": "ggerganov/whisper.cpp"}
MODEL_REMOTE = {"ivrit-ai/whisper-large-v3-turbo-ggml": "ggml-model.bin", "ggerganov/whisper.cpp": "ggml-large-v3-turbo.bin"}
MODEL_PINS = {   # (the fixed version, the SHA-256 of the file: from Hugging Face, 25.12.2026)
    "ivrit-ai/whisper-large-v3-turbo-ggml": ("2130c78e4a9cb4914cc4df91a1c3031407789705",
                                             "c8090411113357097bfafc2b8e228ec1639fa7f5fe4ecb5d054ac0ccef8641b1"),
    "ggerganov/whisper.cpp": ("5359861c739e955e79d9a303bcbc70fb988958b1",
                              "1fc70f774d38eb169993ac391eea357ef47c88757ef72ee5943879b7e8e2bc69"),
}


def model_files(repo, files):
    """Of all the files of the repository only the model itself is downloaded, and it is kept as model.bin (the name everything else checks)."""
    size = files.get(MODEL_REMOTE.get(repo, "model.bin"))
    return {"model.bin": size} if size else {}


class Segment:
    __slots__ = ("start", "end", "text")

    def __init__(self, start, end, text):
        self.start, self.end, self.text = start, end, text


class WhisperModel:
    """whisper.cpp behind the few calls of faster-whisper that Hevanti uses. The silence filter is the same one (Silero, from faster-whisper)."""

    def __init__(self, path, gpu=True):
        with open(path, "rb") as f:   # (pywhispercpp only logs that a file is missing or is not a model, and the first transcription then ends all of Hevanti)
            if f.read(4) != b"lmgg":
                raise OSError("model.bin is not a whisper.cpp model")
        from pywhispercpp.model import Model
        self._lock = threading.Lock()   # (one transcription at a time: unlike faster-whisper, its state is not shared between threads)
        self._model = Model(path, context_params={"use_gpu": gpu, "flash_attn": True}, redirect_whispercpp_logs_to=None,
                            n_threads=max(2, min(8, (os.cpu_count() or 4) - 2)), print_progress=False, print_realtime=False, print_timestamps=False)

    def transcribe(self, audio, language="he", beam_size=1, vad_filter=False, condition_on_previous_text=False, initial_prompt=None, **_):
        import numpy as np
        audio, back = np.asarray(audio, dtype=np.float32), None
        if vad_filter:
            from faster_whisper.vad import SpeechTimestampsMap, collect_chunks, get_speech_timestamps
            speech = get_speech_timestamps(audio)
            if not speech:
                return [], None
            audio = np.concatenate(collect_chunks(audio, speech)[0])
            back = SpeechTimestampsMap(speech, 16000).get_original_time
        if len(audio) < 17600:   # whisper.cpp refuses less than a second
            audio = np.pad(audio, (0, 17600 - len(audio)))
        with self._lock:
            found = self._model.transcribe(audio, language=language, initial_prompt=initial_prompt or "", no_context=True, suppress_nst=True)
        out = []
        for s in found:
            a, b = s.t0 / 100.0, s.t1 / 100.0
            out.append(Segment(back(a), back(b, is_end=True), s.text) if back else Segment(a, b, s.text))
        return out, None


def load_model():
    """(model, beam, description), as live_transcribe.load_model gives. The description does not end with "GPU": the live loop then works in
    the short pieces and with the light draft of a computer with no NVIDIA card, which suit a laptop. To be measured on a real Mac."""
    import numpy as np
    name = MODEL_NAMES[L.model_lang(L.LANG)]
    path = os.path.join(L.model_path(name), "model.bin")
    L.log("טוען את מודל התמלול...")
    model = WhisperModel(path, gpu=os.environ.get("LT_MAC_GPU", "1") != "0")
    model.transcribe(np.zeros(16000, dtype=np.float32), language=L.LANG)
    return model, 1, name + " / Mac"


# ---------- windows and screenshots ----------
# All places are in points, from the top left corner of the main screen (what Quartz gives for windows and for screens). A picture of a
# Retina screen has more pixels than points; live_transcribe already works that out from the size of the picture.
NO_SCREEN_NOTICE = ("אין להבנתי אישור לצלם את המסך, אז לא יישמרו שקפים. לאישור: הגדרות המערכת, פרטיות ואבטחה, הקלטת מסך ושמע "
                    "(Screen & System Audio Recording), להדליק ליד הבנתי, ולפתוח את הבנתי מחדש. התמלול ממשיך כרגיל.")
NO_SHOT_ERROR = "לא הצלחתי לצלם את המסך. אולי חסר אישור: הגדרות המערכת, פרטיות ואבטחה, הקלטת מסך ושמע."
OWN = "hevanti"               # the "program" of Hevanti's own windows, whatever the Mac calls the process: always painted grey
SYSTEM_OWNERS = {"window server", "dock", "control center", "notification center", "spotlight", "systemuiserver", "wallpaper", "screencaptureui"}
SHOT_MAX_W = 2560             # pixels: a slide is saved no wider than this (a Retina screen is far wider, and the text is as clear)
BROWSER_TAIL = r"\s[-–—]\s(?:Google Chrome|Microsoft Edge|Brave|Mozilla Firefox|Vivaldi|Opera)(?:\s[-–—(].*)?$"


def screen_allowed(ask=False):
    """May Hevanti photograph the screen? ask: when it may not, macOS shows its own question (once)."""
    import Quartz
    return bool(Quartz.CGPreflightScreenCaptureAccess() or (ask and Quartz.CGRequestScreenCaptureAccess()))


def pick_windows(raw, own_pid):
    """The Mac's list of windows -> [(title, program, (left, top, right, bottom))], top first, like Windows' list. A window with no title
    stays in it: it hides what is under it, and an AI's window is known by its program."""
    out = []
    for w in raw:
        owner = str(w.get("kCGWindowOwnerName") or "")
        own = w.get("kCGWindowOwnerPID") == own_pid
        prog = OWN if own else owner
        if owner.lower() in SYSTEM_OWNERS or float(w.get("kCGWindowAlpha", 1)) <= 0.01:
            continue
        # layer 0: ordinary windows. Above it: menus, tooltips, floating windows - only Hevanti's own and the AI's matter
        if w.get("kCGWindowLayer", 0) != 0 and not own and prog.lower() not in L.MASK_EXE:
            continue
        b = w.get("kCGWindowBounds") or {}
        x, y, wd, h = (float(b.get(k, 0)) for k in ("X", "Y", "Width", "Height"))
        out.append((str(w.get("kCGWindowName") or ""), prog, (round(x), round(y), round(x + wd), round(y + h))))
    return out


def visible_windows():
    import Quartz
    raw = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements, Quartz.kCGNullWindowID)
    if raw is None:
        raise OSError("no list of windows")
    return pick_windows(raw, os.getpid())


def page_windows():
    """The windows that show Hevanti's page (its own window, or a browser's)."""
    import re
    return [rc for title, _prog, rc in visible_windows() if L.is_page_title(re.sub(BROWSER_TAIL, "", title.strip(L._DIR_MARKS)))]


def page_rect(v, wins=None, backing=None):
    """live_transcribe.screen_rect on a Mac. The page reports CSS pixels and the ratio to real pixels; the screen here is in points. When
    the numbers do not fit the window (a side bar, a zoom that the browser does not report) there is no picture: never a guess."""
    if wins is None:
        try:
            wins = page_windows()
        except Exception:
            wins = []
    win = L.pick_page_window(v, wins)
    if win is None:
        return None
    zoom = float(v.get("dpr") or 1) / (backing or _scale_at(win))
    if abs(float(v["iw"]) * zoom - (win[2] - win[0])) > 4:
        return None
    return L.rect_in_window(dict(v, dpr=zoom), win)


def _displays():
    """[(id, (left, top, width, height) in points, pixels per point)], the main screen first."""
    import Quartz
    _err, ids, n = Quartz.CGGetActiveDisplayList(16, None, None)
    out = []
    for d in list(ids or [])[:n]:
        b, mode = Quartz.CGDisplayBounds(d), Quartz.CGDisplayCopyDisplayMode(d)
        px, pt = Quartz.CGDisplayModeGetPixelWidth(mode) if mode else 0, Quartz.CGDisplayModeGetWidth(mode) if mode else 0
        out.append((d, (int(b.origin.x), int(b.origin.y), int(b.size.width), int(b.size.height)), px / pt if px and pt else 1.0))
    return out


def _scale_at(rc):
    shown = _displays()
    mons = [None] + [dict(zip(("left", "top", "width", "height"), b)) for _d, b, _s in shown]
    return shown[L.monitor_of_rect(mons, rc, 1) - 1][2] if shown else 1.0


def wait_for(call, seconds=15):
    """A macOS call that answers later, through a handler(value, error): its value."""
    box, done = [], threading.Event()

    def handler(value, error):   # (must return nothing: a value here ends the program)
        box.append((value, error))
        done.set()
    call(handler)
    if not done.wait(seconds):
        raise TimeoutError("macOS did not answer")
    value, error = box[0]
    if error is not None or value is None:
        raise OSError(str(error))
    return value


class Shot:
    """The names that ScreenWatcher reads from a picture."""

    def __init__(self, bgra, width, height):
        self.bgra, self.width, self.height, self.size = bgra, width, height, (width, height)

    @property
    def rgb(self):
        import numpy as np
        return np.frombuffer(self.bgra, np.uint8).reshape(-1, 4)[:, 2::-1].tobytes()


class Screen:
    """In place of mss, which uses a call that new versions of macOS no longer allow: ScreenCaptureKit, in the same shape."""

    def __init__(self):
        rects = [b for _d, b, _s in _displays()]
        if not rects:
            raise OSError("no screen")
        left, top = min(r[0] for r in rects), min(r[1] for r in rects)
        whole = (left, top, max(r[0] + r[2] for r in rects) - left, max(r[1] + r[3] for r in rects) - top)
        self.monitors = [dict(zip(("left", "top", "width", "height"), r)) for r in [whole] + rects]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def grab(self, area):
        import objc
        import Quartz
        import ScreenCaptureKit as SCK
        with objc.autorelease_pool():
            shown = _displays()
            mons = [None] + [dict(zip(("left", "top", "width", "height"), b)) for _d, b, _s in shown]
            rc = (area["left"], area["top"], area["left"] + area["width"], area["top"] + area["height"])
            number, (dl, dt, dw, dh), scale = shown[L.monitor_of_rect(mons, rc, 1) - 1]
            if not (dl <= rc[0] and dt <= rc[1] and rc[2] <= dl + dw and rc[3] <= dt + dh):
                raise ValueError("the area is not on one screen")
            content = wait_for(lambda h: SCK.SCShareableContent.getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(
                False, True, h))
            display = next((d for d in content.displays() if d.displayID() == number), None)
            if display is None:
                raise OSError("the screen is gone")
            scale = max(1.0, min(scale, SHOT_MAX_W / area["width"]))
            w, h = round(area["width"] * scale), round(area["height"] * scale)
            conf = SCK.SCStreamConfiguration.alloc().init()
            conf.setSourceRect_(Quartz.CGRectMake(rc[0] - dl, rc[1] - dt, area["width"], area["height"]))
            conf.setWidth_(w)
            conf.setHeight_(h)
            conf.setShowsCursor_(False)
            image = wait_for(lambda h: SCK.SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_(
                SCK.SCContentFilter.alloc().initWithDisplay_excludingWindows_(display, []), conf, h))
            data = bytearray(w * h * 4)
            ctx = Quartz.CGBitmapContextCreate(data, w, h, 8, w * 4, Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB),
                                               Quartz.kCGImageAlphaNoneSkipFirst | Quartz.kCGBitmapByteOrder32Little)   # (B, G, R, unused)
            Quartz.CGContextDrawImage(ctx, Quartz.CGRectMake(0, 0, w, h), image)
            Quartz.CGContextFlush(ctx)
            return Shot(bytes(data), w, h)
