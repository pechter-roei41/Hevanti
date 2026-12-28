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
    home = os.path.expanduser("~")   # an app opened from Finder gets a PATH with none of the folders that programs are installed to
    have = os.environ.get("PATH", "").split(os.pathsep)
    os.environ["PATH"] = os.pathsep.join(have + [d for d in (os.path.join(home, ".local", "bin"), "/opt/homebrew/bin", "/usr/local/bin",
                                                             os.path.join(home, ".npm-global", "bin")) if d not in have])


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


def reveal(path):
    """Show a file in Finder."""
    subprocess.Popen(["open", "-R", path])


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


# ---------- the app, the quick start, the floating window and the round button ----------
# On Windows these are windows of Edge or Chrome. A Mac has neither for sure, and a floating window over a full-screen lecture has to be the
# app's own, so here every window is Hevanti's own, showing the same pages with the Mac's web view (WebKit). AppKit works only on the main
# thread: run() gives it that thread and moves live_transcribe.main() to another; on_main() is how everything else reaches a window.
WINDOW_NAMES = (   # these names of live_transcribe (Windows' windows) are answered here: see take_over()
    "open_app_window", "show_open_app_window", "app_window_is_open", "app_window_closed", "minimize_app_window", "close_our_windows",
    "quick_window_to_front", "_front_quick_window", "_minimize_app_then_front_quick", "hide_quick_window", "close_quick_window",
    "_hide_quick_when_app_born", "_mini_user32", "_find_quick", "toggle_mini", "prewarm_mini", "set_mini_opacity", "MiniButton",
    "_windows_dark", "_windows_animations_on", "_button_keeps_running", "on_window_close")
UI = {"on": False, "app": None, "quick": None, "mini": None, "closed": False, "classes": None, "keep": [], "quit": []}
APP_SIZE = (1180, 820)
OVER_ALL = (1 << 0) | (1 << 4) | (1 << 8) | (1 << 18)   # on every desktop, does not move with them, over a full-screen app, whatever app is in front


def take_over():
    L.CONNECT_NEXT.update(CONNECT_NEXT)
    for name in WINDOW_NAMES:
        setattr(L, name, globals()[name])


def on_main(fn, wait=True):
    """Run fn on the main thread. wait: its answer (an error in it is raised here)."""
    if threading.current_thread() is threading.main_thread():
        return fn()
    from PyObjCTools import AppHelper
    box, done = {}, threading.Event()

    def call():
        try:
            box["value"] = fn()
        except Exception as e:
            box["error"] = e
            if not wait:
                L.save_error("window")
        finally:
            done.set()
    AppHelper.callAfter(call)
    if not wait:
        return None
    if not done.wait(20):
        raise TimeoutError("the window did not answer")
    if "error" in box:
        raise box["error"]
    return box["value"]


def _with_ui(fn, otherwise=False):
    """fn() on the main thread, or `otherwise` when there are no windows (tests, no screen) or it failed (written to the error log)."""
    if not UI["on"]:
        return otherwise
    try:
        return on_main(fn)
    except Exception:
        L.save_error("window")
        return otherwise


def own_page(url):
    """Is this address a page of this Hevanti? (Anything else opens in the student's browser, never inside Hevanti's window.)"""
    import urllib.parse
    try:
        a, b = urllib.parse.urlsplit(str(url)), urllib.parse.urlsplit(str(L.APP.url or ""))
        return bool(b.netloc) and (a.scheme, a.netloc) == (b.scheme, b.netloc)
    except ValueError:
        return False


def _open_outside(url):
    import AppKit
    from Foundation import NSURL
    if str(url).split(":", 1)[0].lower() in ("http", "https", "mailto"):
        AppKit.NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(str(url)))


def _reply(block, value):
    """Answer WebKit's question (a "block"). PyObjC does not know the form of this one when it reaches a class of ours ("cannot call block without
    a signature"), so its function is called directly: it is the third word of every block. value: a number, or an object (None: nothing)."""
    import ctypes
    import objc
    at = objc.pyobjc_id(block)
    fn = ctypes.cast(at + 16, ctypes.POINTER(ctypes.c_void_p))[0]
    if isinstance(value, int):
        ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_long)(fn)(at, value)
    else:
        ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(fn)(at, None if value is None else objc.pyobjc_id(value))


def _classes():
    """The Mac classes behind the windows (made once: a name can be registered only once in a process)."""
    if UI["classes"]:
        return UI["classes"]
    import AppKit
    import objc
    import WebKit
    from Foundation import NSObject

    def typed(protocol, selector):   # (a yes/no answer has two spellings in Apple's libraries, and the wrong one is refused: Apple's own is asked for)
        found = objc.protocolNamed(protocol).descriptionForInstanceMethod_(selector)
        return objc.typedSelector(found["typestr"] if isinstance(found, dict) else found[1])

    class HevantiPanel(AppKit.NSPanel):
        def canBecomeKeyWindow(self):   # (a question is typed in it, while the lecture stays the active app)
            return True

    class HevantiWindows(NSObject, protocols=[objc.protocolNamed("WKNavigationDelegate"), objc.protocolNamed("WKUIDelegate"),
                                              objc.protocolNamed("NSWindowDelegate"), objc.protocolNamed("NSApplicationDelegate")]):
        # --- the page
        def webView_decidePolicyForNavigationAction_decisionHandler_(self, _web, action, answer):
            url, frame = str(action.request().URL().absoluteString()), action.targetFrame()
            if frame is not None and frame.isMainFrame() and not own_page(url) and not url.startswith("about:"):
                _open_outside(url)
                _reply(answer, int(WebKit.WKNavigationActionPolicyCancel))
            else:
                _reply(answer, int(WebKit.WKNavigationActionPolicyAllow))

        def webView_createWebViewWithConfiguration_forNavigationAction_windowFeatures_(self, _web, _conf, action, _features):
            url = str(action.request().URL().absoluteString())   # (a link to a new window)
            if own_page(url):
                _show_app(url)
            else:
                _open_outside(url)
            return None

        def webView_runOpenPanelWithParameters_initiatedByFrame_completionHandler_(self, _web, params, _frame, answer):
            panel = AppKit.NSOpenPanel.openPanel()
            panel.setAllowsMultipleSelection_(params.allowsMultipleSelection())
            _reply(answer, panel.URLs() if panel.runModal() == AppKit.NSModalResponseOK else None)

        def webViewWebContentProcessDidTerminate_(self, web):
            web.reload()

        # --- the windows
        @typed("NSWindowDelegate", b"windowShouldClose:")
        def windowShouldClose_(self, win):
            if win is UI["mini"]:   # (hidden, not closed: the next press of the button shows it at once)
                threading.Thread(target=lambda: toggle_mini(hide_only=True), daemon=True).start()
                return False
            return True

        def windowWillClose_(self, note):
            _forget(note.object())

        # --- the app
        def applicationShouldTerminate_(self, _app):
            L.APP.quit_evt.set()   # (main() saves the lecture, closes the windows and ends the program)
            return AppKit.NSTerminateCancel

        @typed("NSApplicationDelegate", b"applicationShouldHandleReopen:hasVisibleWindows:")
        def applicationShouldHandleReopen_hasVisibleWindows_(self, _app, _visible):   # a click on the icon in the Dock
            threading.Thread(target=_reopen, daemon=True).start()
            return False

        @typed("NSApplicationDelegate", b"applicationShouldTerminateAfterLastWindowClosed:")
        def applicationShouldTerminateAfterLastWindowClosed_(self, _app):
            return False

        def tick_(self, _timer):
            _tick()

    class HevantiButtonView(AppKit.NSImageView):
        def acceptsFirstMouse_(self, _event):
            return True

        def mouseDown_(self, _event):
            pass

        def mouseUp_(self, _event):
            UI["button"].clicked()

        def mouseEntered_(self, _event):
            UI["button"].hover(1.0)

        def mouseExited_(self, _event):
            UI["button"].hover(0.0)

        def resetCursorRects(self):
            self.addCursorRect_cursor_(self.bounds(), AppKit.NSCursor.pointingHandCursor())
    UI["classes"] = (HevantiPanel, HevantiWindows, HevantiButtonView)
    return UI["classes"]


def _reopen():
    if not show_open_app_window() and not quick_window_to_front():
        L.open_start_window(L.APP.link, {"kind": "home"})


def _tick():
    """Ten times a second: a window is named like its page (the page changes its name, and choosing a window goes by it)."""
    for kind in ("app", "quick", "mini"):
        win = UI[kind]
        if win is not None:
            title = win.contentView().title()
            if title and title != win.title():
                win.setTitle_(title)


def _forget(win):
    for kind in ("app", "quick"):
        if win is UI[kind]:
            UI[kind] = None
            if kind == "app":
                UI["closed"] = True
            web = win.contentView()
            web.stopLoading()
            web.setNavigationDelegate_(None)
            web.setUIDelegate_(None)


def _work_area():
    """(left, top, right, bottom) of the main screen without the menu bar and the Dock, from the top left; and the screen's height."""
    import AppKit
    screen = AppKit.NSScreen.screens()[0]
    f, high = screen.visibleFrame(), screen.frame().size.height
    return (int(f.origin.x), int(high - f.origin.y - f.size.height), int(f.origin.x + f.size.width), int(high - f.origin.y)), high


def _make_window(url, size, floating=False):
    import AppKit
    import WebKit
    from Foundation import NSURL, NSMakeRect, NSURLRequest
    panel_class, _d, _v = _classes()
    style = (AppKit.NSWindowStyleMaskTitled | AppKit.NSWindowStyleMaskClosable | AppKit.NSWindowStyleMaskResizable
             | (AppKit.NSWindowStyleMaskNonactivatingPanel if floating else AppKit.NSWindowStyleMaskMiniaturizable))
    kind = panel_class if floating else AppKit.NSWindow
    (left, top, right, bottom), high = _work_area()
    w, h = min(size[0], right - left), min(size[1], bottom - top)
    x, y = left + (right - left - w) // 2, top + (bottom - top - h) // 2
    win = kind.alloc().initWithContentRect_styleMask_backing_defer_(NSMakeRect(0, 0, w, h), style, AppKit.NSBackingStoreBuffered, False)
    win.setReleasedWhenClosed_(False)
    win.setFrame_display_(NSMakeRect(x, high - y - h, w, h), False)
    win.setTitle_("הבנתי")
    win.setDelegate_(UI["delegate"])
    conf = WebKit.WKWebViewConfiguration.alloc().init()
    conf.preferences().setElementFullscreenEnabled_(True)
    conf.setMediaTypesRequiringUserActionForPlayback_(WebKit.WKAudiovisualMediaTypeNone)
    web = WebKit.WKWebView.alloc().initWithFrame_configuration_(NSMakeRect(0, 0, w, h), conf)
    web.setNavigationDelegate_(UI["delegate"])
    web.setUIDelegate_(UI["delegate"])
    win.setContentView_(web)
    web.loadRequest_(NSURLRequest.requestWithURL_(NSURL.URLWithString_(url)))
    if floating:
        win.setLevel_(AppKit.NSStatusWindowLevel)
        win.setHidesOnDeactivate_(False)
        win.setCollectionBehavior_(OVER_ALL)
        win.setMinSize_((280, 320))
    else:
        win.setMinSize_((360, 420))
    return win


def _front(win):
    import AppKit
    if win.isMiniaturized():
        win.deminiaturize_(None)
    AppKit.NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
    win.makeKeyAndOrderFront_(None)
    win.makeFirstResponder_(win.contentView())


def _show_app(url):
    if UI["app"] is not None:
        UI["app"].close()
    win = _make_window(url, APP_SIZE)
    win.setFrameAutosaveName_("HevantiApp")   # (the size and the place the student left it in)
    UI["app"], UI["closed"] = win, False
    _front(win)


def open_app_window(url, size=None, center=False, profile=None, track=True):
    """The app, or (with a size) the quick-start window."""
    def show():
        if size is None:
            _show_app(url)
        else:
            if UI["quick"] is not None:
                UI["quick"].close()
            UI["quick"] = _make_window(url, size)
            _front(UI["quick"])
        return True
    return _with_ui(show)


def app_window_is_open():
    return _with_ui(lambda: UI["app"] is not None)


def show_open_app_window():
    def show():
        if UI["app"] is None:
            return False
        _front(UI["app"])
        return True
    return _with_ui(show)


def app_window_closed():
    """True once, after the student closed the app's window."""
    was, UI["closed"] = UI["closed"], False
    return was


def minimize_app_window():
    def small():
        if UI["app"] is None:
            return False
        UI["app"].miniaturize_(None)
        return True
    return _with_ui(small)


def _mini_user32():
    return None


def _find_quick(_u=None):
    return UI["quick"]


def quick_window_to_front():
    def show():
        if UI["quick"] is None:
            return False
        _front(UI["quick"])
        return True
    return _with_ui(show)


def _front_quick_window():
    quick_window_to_front()


def _minimize_app_then_front_quick():
    L.QUICK_READY.wait(L.QUICK_READY_WAIT_S)   # (its page is drawn: only then the app steps aside)
    minimize_app_window()
    quick_window_to_front()


def hide_quick_window():
    def hide():
        if UI["quick"] is None:
            return False
        UI["quick"].orderOut_(None)
        return True
    return _with_ui(hide)


def close_quick_window():
    def close():
        if UI["quick"] is None:
            return False
        UI["quick"].close()
        return True
    return _with_ui(close)


def _hide_quick_when_app_born(_before, wait=0, poll=0):
    close_quick_window()   # (the app's window is already there: it is made in this program)


def close_our_windows(wait=True):
    def close():
        for kind in ("app", "quick", "mini"):
            win = UI[kind]
            if win is not None:
                if kind == "mini":
                    win.orderOut_(None)
                    UI["mini"] = None
                else:
                    win.close()
        UI["closed"] = False
        if UI.get("button"):
            UI["button"].hide()
    _with_ui(close)


# --- the floating window
def _mini_shown():
    return UI["mini"] is not None and bool(UI["mini"].isVisible())


def _make_mini():
    UI["mini"] = _make_window(L.APP.link("mini"), L.MINI_SIZE, floating=True)
    UI["mini"].setAlphaValue_(L.mini_opacity() / 100.0)


def _fade(win, start, end, then=None):
    import AppKit
    if not L._motion_allowed():
        win.setAlphaValue_(end)
        if then:
            then()
        return
    win.setAlphaValue_(start)

    def change(ctx):
        ctx.setDuration_(L.MINI_ANIM_S)
        win.animator().setAlphaValue_(end)
    AppKit.NSAnimationContext.runAnimationGroup_completionHandler_(change, then or (lambda: None))


def toggle_mini(hide_only=False, show_only=False):
    """Show or hide the floating window. It never makes Hevanti the active app, so a full-screen lecture stays where it is."""
    def turn():
        solid = L.mini_opacity() / 100.0
        if _mini_shown() and not show_only:
            win = UI["mini"]

            def gone():
                win.orderOut_(None)
                win.setAlphaValue_(solid)
            _fade(win, win.alphaValue(), 0.0, gone)
            return {"ok": True, "shown": False}
        if hide_only:
            return {"ok": True, "shown": False}
        if UI["mini"] is None:
            _make_mini()
        win, was = UI["mini"], _mini_shown()
        key, on_screen = L._mini_session_key(), win.screen() is not None or not was
        if key != L._MINI_STATE["key"] or not UI.get("mini_placed") or not on_screen:   # the first time in a lecture: above the round button
            L._MINI_STATE["key"], UI["mini_placed"] = key, True
            area, high = _work_area()
            size = win.frame().size
            x, y = L._mini_xy_above(area, L.mini_btn_corner(), MiniButton.SIZE, 12, int(size.width), int(size.height), 8)
            win.setFrameTopLeftPoint_((x, high - y))
        if not was:
            _fade(win, 0.0, solid)
        win.orderFrontRegardless()
        win.makeKeyWindow()
        win.makeFirstResponder_(win.contentView())
        return {"ok": True, "shown": True}
    return _with_ui(turn, {"ok": False, "error": "החלון הצף לא נפתח. אפשר לנסות שוב."})


def prewarm_mini():
    """The floating window's page is loaded before it is asked for, so the first press shows it at once."""
    def make():
        if UI["mini"] is not None or not L.APP.url:
            return False
        _make_mini()
        return True
    return _with_ui(make)


def set_mini_opacity(value):
    try:
        pct = max(30, min(100, int(value)))
    except (TypeError, ValueError):
        return {"ok": False, "error": "מספר בין 30 ל-100."}
    L.save_settings(mini_opacity=pct)
    _with_ui(lambda: UI["mini"] is not None and UI["mini"].setAlphaValue_(pct / 100.0))
    return {"ok": True, "opacity": pct}


def _windows_dark():
    try:
        import AppKit
        look = AppKit.NSApplication.sharedApplication().effectiveAppearance()
        return "dark" in str(look.name()).lower()
    except Exception:
        return False


def _windows_animations_on():
    try:
        import AppKit
        return not AppKit.NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion()
    except Exception:
        return True


def _button_keeps_running():
    return UI["on"]


def on_window_close(fn):
    """fn() saves the lecture when the Mac ends Hevanti from outside (a shutdown, "force quit" is not one of them)."""
    UI["quit"].append(fn)


# --- the round button
class MiniButton:
    """The round button at the edge of the screen: the pictures are drawn by live_transcribe (_button_image, _button_shadow, _toast_image), here
    they are only shown. Three small windows that never take the keyboard: the shadow, the button, and the message above it."""
    SIZE = 56
    PAD, SHADOW, MARGIN = 9, 14, 12

    def __init__(self, wanted, on_click):
        self.wanted, self.on_click = wanted, on_click
        self.turn, self.halo, self.halo_to, self.last = 0.0, 0.0, 0.0, 0.0
        self.sig = self.corner = self.pulsed = None
        self.pulse_until, self.toast_until, self.toast_kind, self.failed = 0.0, 0.0, "", False
        self.seen = {}

    def start(self):
        if UI["on"]:
            on_main(self._make, wait=False)

    def _panel(self, side, clicks, view):
        import AppKit
        from Foundation import NSMakeRect
        win = AppKit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, side, side), AppKit.NSWindowStyleMaskBorderless | AppKit.NSWindowStyleMaskNonactivatingPanel, AppKit.NSBackingStoreBuffered, False)
        win.setReleasedWhenClosed_(False)
        win.setOpaque_(False)
        win.setBackgroundColor_(AppKit.NSColor.clearColor())
        win.setHasShadow_(False)
        win.setLevel_(AppKit.NSStatusWindowLevel)
        win.setHidesOnDeactivate_(False)
        win.setCollectionBehavior_(OVER_ALL)
        if not clicks:
            win.setIgnoresMouseEvents_(True)
        win.setContentView_(view)
        return win

    def _make(self):
        import AppKit
        from Foundation import NSMakeRect, NSRunLoop, NSRunLoopCommonModes, NSTimer
        _p, delegate, view_class = _classes()
        self.scale = max(1, int(round(AppKit.NSScreen.screens()[0].backingScaleFactor())))
        W, SW = self.SIZE + 2 * self.PAD, self.SIZE + 2 * self.SHADOW
        self.view = view_class.alloc().initWithFrame_(NSMakeRect(0, 0, W, W))
        self.view.addTrackingArea_(AppKit.NSTrackingArea.alloc().initWithRect_options_owner_userInfo_(
            NSMakeRect(self.PAD, self.PAD, self.SIZE, self.SIZE), AppKit.NSTrackingMouseEnteredAndExited | AppKit.NSTrackingActiveAlways, self.view, None))
        self.view.setAccessibilityRole_(AppKit.NSAccessibilityButtonRole)
        self.view.setAccessibilityLabel_("הבנתי: החלון הצף")
        shadow = AppKit.NSImageView.alloc().initWithFrame_(NSMakeRect(0, 0, SW, SW))
        shadow.setImage_(self._image(L._button_shadow(self.SIZE * self.scale, self.SHADOW * self.scale)))
        self.toast_view = AppKit.NSImageView.alloc().initWithFrame_(NSMakeRect(0, 0, 10, 10))
        self.under, self.win, self.toast = self._panel(SW, False, shadow), self._panel(W, True, self.view), self._panel(10, False, self.toast_view)
        self.win.setTitle_("הבנתי - כפתור שאלות")
        self.seen = {k: getattr(L.APP, k) for k in ("mark_n", "saved_n", "idle_n")}
        UI["button"] = self
        self.target_class = _button_timer_class()
        self.target = self.target_class.alloc().init()
        self.timer = NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(1 / 30.0, self.target, b"tick:", None, True)
        NSRunLoop.mainRunLoop().addTimer_forMode_(self.timer, NSRunLoopCommonModes)

    def _image(self, picture):
        import io
        import AppKit
        from Foundation import NSData
        buf = io.BytesIO()
        picture.save(buf, "PNG", compress_level=1)
        data = buf.getvalue()
        im = AppKit.NSImage.alloc().initWithData_(NSData.dataWithBytes_length_(data, len(data)))
        im.setSize_((picture.width / self.scale, picture.height / self.scale))
        return im

    def hover(self, to):
        self.halo_to = to

    def clicked(self):
        threading.Thread(target=self.on_click, daemon=True).start()

    def hide(self):
        for w in (self.under, self.win, self.toast):
            w.orderOut_(None)
        self.timer.invalidate()

    def _look(self):
        """What it shows: (recording: the red dot / a recording in the player / nothing, which side, light or night)."""
        s = L.APP.session
        rec = bool(s is not None and not s.done and s.kind == "live" and not s.stop.is_set())
        if not rec and s is not None and not s.done and s.kind == "rec" and s.ready and not s.stop.is_set() and not getattr(s, "detached", False):
            rec = "play"
        return rec, "right" if self.corner in ("br", "tr") else "left", _windows_dark() if not L.ui_theme() else L.ui_theme() == "dark"

    def _place(self):
        import types
        area, high = _work_area()
        self.area = types.SimpleNamespace(left=area[0], top=area[1], right=area[2], bottom=area[3])
        self.x, self.y = L._mini_btn_xy(self.area, self.corner, self.SIZE, self.MARGIN)
        for w, pad in ((self.win, self.PAD), (self.under, self.SHADOW)):
            w.setFrameTopLeftPoint_((self.x - pad, high - self.y + pad))

    def step(self):
        """30 times a second. Most of the time nothing has changed and nothing is drawn."""
        try:
            self._step()
        except Exception:
            if not self.failed:
                self.failed = True
                L.save_error("floating button")

    def _step(self):
        now, up, still = time.time(), _mini_shown(), not L._motion_allowed() if int(time.time() * 30) % 10 == 0 or not hasattr(self, "still") else self.still
        self.still = still
        dt, self.last = min(0.1, now - self.last), now
        corner, area = L.mini_btn_corner(), _work_area()[0]
        if (corner, area) != getattr(self, "place", None):   # (the corner was changed, the Dock moved, another screen)
            self.place, self.corner = (corner, area), corner
            self._place()
        shown = bool(self.win.isVisible())
        if not self.wanted():
            if shown:
                self.win.orderOut_(None)
                self.under.orderOut_(None)
            return
        if not shown:
            self.under.orderFrontRegardless()
            self.win.orderFrontRegardless()
        key = L._mini_session_key()
        if key is not None and key != self.pulsed and not up:   # the first time in each lecture: it blinks for a few seconds
            self.pulse_until = now + 3.6
        if key is not None:
            self.pulsed = key
        to = 1.0 if up else 0.0
        self.turn = to if still else min(to, self.turn + dt / L.MINI_ANIM_S) if to > self.turn else max(to, self.turn - dt / L.MINI_ANIM_S)
        self.halo = self.halo_to if still else (min(1.0, self.halo + dt / 0.16) if self.halo_to else max(0.0, self.halo - dt / 0.16))
        rec, side, dark = self._look()
        dot = round(L._rec_dot_scale(now), 4) if rec is True and not still else 1.0
        blink = now < self.pulse_until and not up and int((self.pulse_until - now) * 2.5) % 2 == 0
        sig = (round(self.turn, 3), rec, side, dark, dot, round(self.halo * 8) / 8.0)
        if sig != self.sig:
            self.sig = sig
            k = self.scale
            self.view.setImage_(self._image(L._button_image(self.SIZE * k, L._bezier_ease(sig[0]), rec, side, dark, dot, pad=self.PAD * k, hover=sig[5])))
        alpha = 0.27 if blink else 1.0
        if self.win.alphaValue() != alpha:
            self.win.setAlphaValue_(alpha)
            self.under.setAlphaValue_(alpha)
        self._messages(now, up, dark)

    def _messages(self, now, up, dark):
        for name, text, glyph, secs in (("mark_n", "סומן", "star", 2.4), ("saved_n", "ההרצאה נשמרה", "check", 4.5),
                                        ("idle_n", "ההרצאה נגמרה? לעצירה: כאן", "pause", 60)):
            n = getattr(L.APP, name)
            if n != self.seen[name]:
                self.seen[name] = n
                if not up:   # (the floating window, when it is open, says it itself)
                    im, w, h = L._toast_image(text, float(self.scale), dark, glyph)
                    w, h = w // self.scale, h // self.scale
                    x, y = L._toast_xy(self.x, self.y, self.SIZE, w, h, self.corner, self.area)
                    self.toast_view.setImage_(self._image(im))
                    self.toast.setContentSize_((w, h))
                    self.toast.setFrameTopLeftPoint_((x, _work_area()[1] - y))
                    self.toast.orderFrontRegardless()
                    self.toast_until = now + secs
        if self.toast_until and (now > self.toast_until or up):
            self.toast_until = 0.0
            self.toast.orderOut_(None)


def _button_timer_class():
    if UI.get("timer_class") is None:
        from Foundation import NSObject

        class HevantiButtonTimer(NSObject):
            def tick_(self, _timer):
                UI["button"].step()
        UI["timer_class"] = HevantiButtonTimer
    return UI["timer_class"]


# ---------- the shortcuts ----------
# The old Carbon call: it works from any program and over a full-screen lecture, and asks the student for no permission (reading the
# keyboard any other way would). By the place of the key, so a Hebrew keyboard works too. The presses arrive on the main thread.
KEY_P, KEY_M, KEY_Q = 35, 46, 12
_KEYS = {"carbon": None, "do": {}, "next": 1}


def _carbon():
    import ctypes
    if _KEYS["carbon"]:
        return _KEYS["carbon"]
    c = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")

    class Kind(ctypes.Structure):
        _fields_ = [("cls", ctypes.c_uint32), ("kind", ctypes.c_uint32)]

    class KeyID(ctypes.Structure):
        _fields_ = [("sig", ctypes.c_uint32), ("id", ctypes.c_uint32)]
    handler = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
    c.GetApplicationEventTarget.restype = ctypes.c_void_p
    c.InstallEventHandler.argtypes = [ctypes.c_void_p, handler, ctypes.c_ulong, ctypes.POINTER(Kind), ctypes.c_void_p, ctypes.c_void_p]
    c.RegisterEventHotKey.argtypes = [ctypes.c_uint32, ctypes.c_uint32, KeyID, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
    c.UnregisterEventHotKey.argtypes = [ctypes.c_void_p]
    c.GetEventParameter.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]

    @handler
    def pressed(_call, event, _data):
        try:
            which = KeyID()
            c.GetEventParameter(event, 0x2D2D2D2D, 0x686B6964, None, ctypes.sizeof(which), None, ctypes.byref(which))   # '----', 'hkid'
            fn = _KEYS["do"].get(which.id)
            if fn:
                threading.Thread(target=fn, daemon=True).start()
        except Exception:
            L.save_error("shortcut")
        return 0
    target = ctypes.c_void_p(c.GetApplicationEventTarget())
    kind = Kind(0x6B657962, 5)   # 'keyb', pressed
    if c.InstallEventHandler(target, pressed, 1, ctypes.byref(kind), None, None):
        raise OSError("the shortcuts' handler was not installed")
    _KEYS["carbon"] = (c, target, KeyID, pressed)
    return _KEYS["carbon"]


def add_key(code, fn):
    """Control+Option+this key runs fn (in a thread), from any program. What to give remove_key, or None: another program holds the key."""
    import ctypes

    def add():
        c, target, KeyID, _keep = _carbon()
        n, ref = _KEYS["next"], ctypes.c_void_p()
        _KEYS["next"] += 1
        if c.RegisterEventHotKey(code, 0x1000 | 0x0800, KeyID(0x48565450, n), target, 0, ctypes.byref(ref)):
            return None
        _KEYS["do"][n] = fn
        return n, ref
    return _with_ui(add, None)


def remove_key(key):
    if key:
        _KEYS["do"].pop(key[0], None)
        _with_ui(lambda: _carbon()[0].UnregisterEventHotKey(key[1]))


def lecture_keys(keys):
    """PauseHotkey's work: the pause and the mark, as long as the lecture runs."""
    if not UI["on"]:
        return
    pause, mark = add_key(KEY_P, keys.toggle), add_key(KEY_M, keys.mark)
    if not pause:
        L.log("הקיצור " + L.PAUSE_HOTKEY + " להשהיית הצילום תפוס בתוכנה אחרת. אפשר להשהות בכפתור בדף.")
    if not mark:
        L.log("הקיצור " + L.MARK_HOTKEY + " לסימון רגע תפוס בתוכנה אחרת. אפשר לסמן בכפתור בדף.")
    keys.stop_evt.wait()
    remove_key(pause)
    remove_key(mark)


def mini_key():
    if UI["on"] and not add_key(KEY_Q, L.toggle_mini):
        L.log("הקיצור " + L.MINI_HOTKEY + " לחלון הצף תפוס בתוכנה אחרת. אפשר לפתוח אותו בכפתור בדף.")


def beep(name):
    """A short sound of the Mac's own (paused, goes on, marked)."""
    def play():
        import AppKit
        sound = AppKit.NSSound.soundNamed_(name)
        return bool(sound and sound.play())
    _with_ui(play)


PAGE_WORDS = (   # what the pages call by its Windows name (the pages themselves are one for both; the longer ones first)
    ("<kbd>Ctrl</kbd>+<kbd>Alt</kbd>", "<kbd>Control</kbd>+<kbd>Option</kbd>"), ("Ctrl+Alt+", "Control+Option+"),
    ("Ctrl+Shift+B", "Command+Shift+B"), ("Ctrl+V", "Command+V"), ("<b>קיצורים מכל תוכנה</b> (Windows):", "<b>קיצורים מכל תוכנה</b>:"),
    ("מסל המחזור של Windows", "מפח האשפה של ה-Mac"),
    (", ומאשרים בחלון של Windows", ""), ("מתקין... אם Windows מבקשת אישור, צריך לאשר.", "מתקין..."), ("פותחת ב-Windows את התיקייה", "פותחת ב-Finder את התיקייה"))


def page(body):
    """A page as a Mac shows it: the keys and the places by their names here."""
    for here, there in PAGE_WORDS:
        body = body.replace(here.encode("utf-8"), there.encode("utf-8"))
    return body


# ---------- reading the slides ----------
# The same Tesseract and the same language files as on Windows (Apple's own reader does not know Hebrew), but as a Python package, so nothing
# is installed on the Mac itself. It runs in a process of its own, at a low priority: the transcription comes first, and a picture
# that breaks it does not take the lecture down.
READER_TIP = "ללחוץ פעם אחת על התקנה: הגדרות, צילום וטשטוש."
READER_URL = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/{}.traineddata"
READER_PINS = {"heb": "11f9e43ab227f786352a50f75c94c2e9906f1baba86d93276da19da7ce0904db",   # (as in install_ocr.ps1)
               "eng": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"}
READER_CODE = ("import os, sys; os.nice(10); import tesserocr as t; a = t.PyTessBaseAPI(path=sys.argv[1], lang=sys.argv[2], psm=t.PSM.AUTO); "
               "a.SetImageFile(sys.argv[3]); w = sys.stdout.buffer.write; w(a.GetUTF8Text().encode()); w(b'\\0'); w(a.GetTSVText(0).encode())")


def slide_reader():
    import importlib.util
    return "tesserocr" if importlib.util.find_spec("tesserocr") else None


def slide_languages():
    have = [x for x in ("heb", "eng") if os.path.isfile(os.path.join(L.tessdata_dir(), x + ".traineddata"))]
    return ([], "+".join(have)) if have else None


def read_slide(path, langs):
    r = subprocess.run([sys.executable, "-c", READER_CODE, L.tessdata_dir(), langs, path], capture_output=True, timeout=120,
                       env=dict(os.environ, OMP_THREAD_LIMIT="1"))
    if r.returncode:
        L.save_error_text("ocr", r.stderr.decode("utf-8", "replace")[-1000:])
        return None
    text, _, tsv = r.stdout.decode("utf-8", "replace").partition("\0")
    L._OCR_STATS[path] = L.ocr_stats("(a line of names, as Tesseract's own program writes)\n" + tsv)
    while len(L._OCR_STATS) > 200:
        L._OCR_STATS.pop(next(iter(L._OCR_STATS)), None)
    return L.clean_ocr(text)


def install_reader():
    """The two language files (about 5 MB), each checked before it is used."""
    import hashlib
    import urllib.request
    try:
        os.makedirs(L.tessdata_dir(), exist_ok=True)
        for lang, pin in READER_PINS.items():
            path = os.path.join(L.tessdata_dir(), lang + ".traineddata")
            for wait in (5, 15, None):
                try:
                    with urllib.request.urlopen(READER_URL.format(lang), timeout=60) as r:
                        data = r.read()
                    break
                except OSError:
                    if wait is None:
                        raise
                    time.sleep(wait)
            if hashlib.sha256(data).hexdigest() != pin:
                raise ValueError(f"The file {lang} is not the expected one (SHA-256)")
            with open(path + ".part", "wb") as f:
                f.write(data)
            os.replace(path + ".part", path)
        if not L.ocr_ok(refresh=True):
            raise ValueError("tesserocr is missing")
        if L._OCR is not None:
            L._OCR.ready = None   # (the reader looks again on its next slide)
        L.OCR_INSTALL.update(state="done", msg="")
    except Exception as e:
        L.save_error("OCR install failed")
        L.OCR_INSTALL.update(state="failed", msg=L.ocr_fail_note(f"{type(e).__name__}: {e}"))


# ---------- the student's own subscription (Claude Code, Codex) ----------
BREW = {"claude": "claude-code", "codex": "codex"}
LOGIN_TEXT = ("נפתח דפדפן: מתחברים שם עם החשבון של המנוי ב-{name}, ואז חוזרים לכאן. "
              "אם החלון של Terminal שנפתח מבקש קוד, מעתיקים את הקוד מהדפדפן ומדביקים שם.")


def cli_install(app):
    """With Homebrew (a Mac has no installer of its own that a program may use): its package. Without: the company's page."""
    import shutil
    info, brew = L.CLI_APPS[app], shutil.which("brew")
    if not brew or app not in BREW:
        return {"ok": False, "text": f"ב-Mac מתקינים את {info['app']} מהאתר: {info['site']}. אחרי ההתקנה חוזרים לכאן ולוחצים \"התחברות\"."}
    L._cli_job(app, "install", f"מתקין את {info['app']}... זה יכול לקחת כמה דקות.")

    def run():
        try:
            p = subprocess.run([brew, "install", "--cask", BREW[app]], stdin=subprocess.DEVNULL, capture_output=True, timeout=L.CLI_INSTALL_S,
                               env=dict(os.environ, NONINTERACTIVE="1"))
            out = f"exit {p.returncode}: " + " ".join((p.stdout + p.stderr).decode("utf-8", "replace").split())[-300:]
        except (OSError, subprocess.SubprocessError) as e:
            out = type(e).__name__
        if L.cli_found("now").get(app):
            return L._cli_job_end(app, True, f"{info['app']} הותקן.")
        L.log(f"brew {BREW[app]}: {out}")
        L._cli_job_end(app, False, f"ההתקנה של {info['app']} לא הצליחה. נסו שוב, או התקינו מהאתר: {info['site']}")
    threading.Thread(target=run, daemon=True, name="cli-install").start()
    return {"ok": True}


class TerminalWindow:
    """A command in a window of Terminal (the subscription's sign-in may ask there for a code). Like a subprocess, as far as cli_login needs."""

    def __init__(self, argv, folder):
        import shlex
        import tempfile
        self.dir = tempfile.mkdtemp(prefix="login-", dir=folder)
        script = os.path.join(self.dir, "hevanti-login.command")   # (Terminal opens a file with this ending, and asks for no permission)
        with open(script, "w", encoding="utf-8") as f:
            f.write("#!/bin/bash\ncd " + shlex.quote(folder) + "\necho $$ > " + shlex.quote(os.path.join(self.dir, "pid"))
                    + "\ntrap 'touch " + shlex.quote(os.path.join(self.dir, "done")) + "' EXIT\n" + shlex.join(argv) + "\n")
        os.chmod(script, 0o700)
        subprocess.run(["open", script], check=True, timeout=20)

    def poll(self):
        return 0 if os.path.exists(os.path.join(self.dir, "done")) else None

    def terminate(self):
        try:
            with open(os.path.join(self.dir, "pid")) as f:
                pid = str(int(f.read()))
        except (OSError, ValueError):
            return
        subprocess.run(["pkill", "-TERM", "-P", pid], timeout=10)   # (the sign-in; the script then ends by itself)
    kill = terminate


CONNECT_NEXT = {
    "claude": "מחובר. עכשיו סגרו את Claude לגמרי (Command+Q) ופתחו אותו שוב. "
              "מהפעם הבאה אפשר פשוט לשאול אותו \"מה המרצה אמר עכשיו?\" או \"מה כתוב בשקף?\".",
    "chatgpt": "מחובר. עכשיו סגרו את ChatGPT לגמרי (Command+Q) ופתחו אותו שוב, עברו למצב Codex, ושאלו שם "
               "\"מה המרצה אמר עכשיו?\". (צריך את ChatGPT ל-Mac מ-chatgpt.com/download.)"}


# --- the program itself
def _menu(app):
    """The menu bar. Without an Edit menu Cmd+C, Cmd+V and Cmd+A do nothing in a page."""
    import AppKit
    bar = AppKit.NSMenu.alloc().init()
    for title, items in (("הבנתי", (("הסתרת הבנתי", "hide:", "h"), None, ("יציאה מהבנתי", "terminate:", "q"))),
                         ("עריכה", (("ביטול", "undo:", "z"), ("ביצוע מחדש", "redo:", "Z"), None, ("גזירה", "cut:", "x"), ("העתקה", "copy:", "c"),
                                    ("הדבקה", "paste:", "v"), ("בחירת הכול", "selectAll:", "a"))),
                         ("חלון", (("מזעור", "performMiniaturize:", "m"), ("סגירה", "performClose:", "w")))):
        menu = AppKit.NSMenu.alloc().initWithTitle_(title)
        for it in items:
            menu.addItem_(AppKit.NSMenuItem.separatorItem() if it is None else
                          AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(*it))
        holder = AppKit.NSMenuItem.alloc().init()
        holder.setSubmenu_(menu)
        bar.addItem_(holder)
    app.setMainMenu_(bar)


def run(main):
    """live_transcribe.main() with the Mac's windows around it. Its answer (or its error) comes back here when it ends. With no windows
    (BZM_NO_BROWSER: the tests) main() simply runs."""
    if os.environ.get("BZM_NO_BROWSER") == "1":
        return main()
    import signal
    import AppKit
    from Foundation import NSRunLoop, NSRunLoopCommonModes, NSTimer
    from PyObjCTools import AppHelper
    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyRegular)
    UI["delegate"] = _classes()[1].alloc().init()
    app.setDelegate_(UI["delegate"])
    _menu(app)
    timer = NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(0.1, UI["delegate"], b"tick:", None, True)
    NSRunLoop.mainRunLoop().addTimer_forMode_(timer, NSRunLoopCommonModes)

    def ended(_sig, _frame):   # the Mac is shutting down, or the terminal was closed
        for fn in UI["quit"]:
            _quietly(fn)
        os._exit(0)
    for name in ("SIGTERM", "SIGHUP"):
        signal.signal(getattr(signal, name), ended)
    signal.signal(signal.SIGINT, lambda *_: L.APP.quit_evt.set())
    box = {}

    def work():
        try:
            box["value"] = main()
        except BaseException as e:   # noqa: BLE001 - raised again below, on the main thread
            box["error"] = e
        finally:
            AppHelper.callAfter(leave)

    def leave():
        UI["on"] = False
        app.stop_(None)   # (takes effect after the next event: here is one)
        app.postEvent_atStart_(AppKit.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
            AppKit.NSEventTypeApplicationDefined, (0, 0), 0, 0, 0, None, 0, 0, 0), True)
    UI["on"] = True
    threading.Thread(target=work, name="hevanti", daemon=True).start()
    app.run()
    if "error" in box:
        if installed() and not isinstance(box["error"], (KeyboardInterrupt, SystemExit)):   # (the app has no black window to say it in)
            alert = AppKit.NSAlert.alloc().init()
            alert.setMessageText_("הבנתי לא הצליח להיפתח")
            alert.setInformativeText_(f"{type(box['error']).__name__}: {box['error']}\n\nהפרטים נשמרו בקובץ error_log.txt")
            alert.runModal()
        raise box["error"]
    return box.get("value")
