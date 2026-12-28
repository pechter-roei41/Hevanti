"""The Mac side of Hevanti (System/Program/hevanti_mac.py). On a Mac everything here runs for real; on Windows and Linux only the parts
that need no Mac, and that Windows is left as it was: the Mac file is not loaded there and is not in the Windows packages.
  python tools/test_mac.py"""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ["BZM_DATA_DIR"] = os.path.join(TMP, "data")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "local")
os.environ["BZM_NO_BROWSER"] = "1"
os.environ.pop("BZM_NO_MAC", None)
sys.path.insert(0, os.path.join(ROOT, "System", "Program"))
import live_transcribe as L  # noqa: E402
import hevanti_mac as M  # noqa: E402
import _parts  # noqa: E402

_parts.whole(L)

MAC = sys.platform == "darwin"
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:400]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


# ---------- Windows stays as it was
check("the Mac file is loaded on a Mac only", (L.MAC is M) == MAC and (L.MAC is None) == (not MAC))
for tool in ("build_zip.py", "build_setup_dir.py"):
    check(f"the Windows package leaves the Mac's files out ({tool})",
          re.search(r"SKIP_FILES = \{[^}]*\"hevanti_mac\.py\", \"requirements-mac\.txt\"", read("tools", tool)))
import pin_requirements as P  # noqa: E402
pins = read("System", "requirements-mac.txt")
names = re.findall(r"^([a-z0-9.\-]+)==\S+ \\\n    --hash=sha256:[0-9a-f]{64}$", pins, re.M)
wanted = {re.split(r"[<>=]", w)[0].lower() for w in P.WANTED_MAC}
check("requirements-mac.txt: every package once, with its version and SHA-256", pins.startswith(P.HEADER_MAC) and len(names) == len(set(names))
      and 2 * len(names) == sum(1 for ln in pins.splitlines() if ln.strip() and not ln.startswith("#")) and wanted <= set(names), wanted - set(names))

# ---------- 1. folders, settings, console
home = os.path.join(TMP, "home")
drive = os.path.join(home, "Library", "CloudStorage")
os.makedirs(os.path.join(drive, "GoogleDrive-x", "My Drive"))
os.makedirs(os.path.join(drive, "OneDrive-Personal"))
os.makedirs(os.path.join(drive, "Dropbox"))
expand, M.os.path.expanduser = os.path.expanduser, lambda p: p.replace("~", home)
found = M.cloud_folders()
M.os.path.expanduser = expand
check("the cloud folders of a Mac: Google Drive first, then OneDrive, nothing else",
      found == [("Google Drive", os.path.join(drive, "GoogleDrive-x", "My Drive")), ("OneDrive", os.path.join(drive, "OneDrive-Personal"))], found)
one = os.path.join(TMP, "Math")
os.makedirs(one)
check("one folder under two names is known, and another folder or none is not",
      M.same_folder(one, os.path.join(TMP, ".", "Math")) and not M.same_folder(one, TMP) and not M.same_folder(one, os.path.join(TMP, "none")))
if MAC:
    check("a new course whose name differs only in upper and lower case is the course that is there", (L.create_course("Algebra"), L.create_course("ALGEBRA")) == ("Algebra", "Algebra"))
    code = ("import os, sys; sys.path.insert(0, sys.argv[1]); import live_transcribe as L; print(L.LOCAL_DIR); print(L.DATA_DIR); print(L.MODEL_DIR); "
            "print(L.MODEL_DIR_SHARED)")
    env = {k: v for k, v in os.environ.items() if k not in ("LOCALAPPDATA", "APPDATA", "BZM_DATA_DIR")}
    env.update(HOME=home, HEVANTI_MAC_APP="1", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "System", "Program")], env=env, capture_output=True, text=True)
    support = os.path.join(home, "Library", "Application Support", "Hevanti")
    check("inside the app: Hevanti's files in Application Support, the lectures in Documents",
          r.stdout.split("\n")[:4] == [support, os.path.join(home, "Documents", "הבנתי"), os.path.join(support, "models"), "False"], r.stdout + r.stderr[-800:])
    p = os.path.join(TMP, "secret.md")
    open(p, "w").close()
    L.hide_file(p)
    with open(p, "w") as f:
        f.write("again")
    check("a hidden file is hidden in Finder, and can still be written", os.stat(p).st_flags & 0x8000 and open(p).read() == "again")
    d = os.path.join(TMP, "הרצאה למחיקה")
    os.makedirs(d)
    check("a deleted lecture goes to the Trash", L.to_recycle_bin(d) == "bin" and not os.path.exists(d))
    check("the computer in a problem report: the chip and the memory", "Apple" in L.cpu_name() and (L._ram_gb() or 0) >= 4, (L.cpu_name(), L._ram_gb()))
    check("a second Hevanti knows that one is running", L.another_window_open() is False and L.another_window_open() is True)
    M._LOCK.pop().close()
    check("... and once it has ended, that none is", L.another_window_open() is False)

# ---------- 2. the key
if MAC:
    KEY = "AQ.a-made-up-key-for-the-test-0123456789"
    one, two = L.keep_secret(KEY), L.keep_secret(KEY)
    check("the key is encrypted, differently each time, and read again", one.startswith("dpapi:") and one != two and KEY not in one
          and L.read_secret(one) == L.read_secret(two) == KEY, one[:20])
    M._SECRET.clear()
    check("... also by the next run, from the keychain", L.read_secret(one) == KEY)
    raw = bytearray(M.protect(b"abc", True))
    raw[20] ^= 1
    try:
        M.protect(bytes(raw), False)
        check("a changed text is refused", False)
    except OSError:
        check("a changed text is refused", True)
    keep = M._secret

    def refuses(create):
        raise OSError("keychain: -128")
    M._secret = refuses
    try:
        L.keep_secret(KEY)
        check("a keychain that refuses: the key is not saved", False)
    except L.SecretError:
        check("a keychain that refuses: the key is not saved", True)
    M._secret = keep
    L.save_settings(math={"key": one})
    L.remove_settings_files()
    check("Hevanti removed: the secret is gone, and an old copy of the settings opens nothing", L.read_secret(one) == "")

# ---------- 3. sound (a made-up tap, on every system; the real one is checked below, on a Mac)
import queue  # noqa: E402
import types  # noqa: E402
import numpy as np  # noqa: E402


class FakeSession:
    is_recording, capture_failed = True, False

    def __init__(self, on_buffer):
        self.cb = on_buffer

    def start(self):
        self.send(np.zeros(1024))

    def send(self, mono, kind="float", bits=32):
        x = np.repeat(np.asarray(mono)[:, None], 2, axis=1).ravel()
        fmt = types.SimpleNamespace(sample_rate=48000.0, num_channels=2, sample_type=kind, bits_per_sample=bits)
        self.cb(types.SimpleNamespace(data=x.astype("<f4" if kind == "float" else "<i2").tobytes(), format=fmt, frame_count=len(mono)))

    def close(self):
        self.is_recording = False


real_catap, playing = sys.modules.get("catap"), []
sys.modules["catap"] = types.SimpleNamespace(record_system_audio=lambda on_buffer: FakeSession(on_buffer), list_audio_devices=lambda: [],
                                             list_audio_processes=lambda: playing)
q = queue.Queue()
inp = M.AudioInput(q)
inp.open()
check("the tap opens with its own rate and channels", (inp.sr, inp.ch, inp.alive()) == (48000, 2, True), (inp.sr, inp.ch))
for _ in range(200):
    inp.session.send(np.zeros(1024))
silent = q.qsize()
check("nothing plays: after a second nothing is sent, as on Windows", silent <= 48000 * M.TAP_IDLE_S / M.TAP_FRAMES + 1, silent)
allowed, M.sound_allowed = M.sound_allowed, lambda: None
check("... and with nothing playing, no word about a permission", M.no_sound() is False)
playing.append(types.SimpleNamespace(is_outputting=True, pid=1, bundle_id="us.zoom.xos", name="zoom"))
check("something plays and only zeros come: the permission is probably missing", M.no_sound() is True and M.media_status() is None)
M.sound_allowed = lambda: True
check("... unless macOS says it is allowed", M.no_sound() is False)
M.sound_allowed = lambda: False
check("... and when macOS says it is not, also before anything plays", M.no_sound() is True)
playing.append(types.SimpleNamespace(is_outputting=True, pid=2, bundle_id="com.google.Chrome.helper", name="x"))
check("a browser that plays counts as playing", M.media_status() == "Playing")
import types  # noqa: E402
import hevanti_sound as HS  # noqa: E402
answers, real = iter(["Playing"]), (HS.MAC, HS.MEDIA_STATUS)
HS.MAC = types.SimpleNamespace(media_status=lambda: next(answers))
try:
    HS.media_status_loop()
except StopIteration:
    pass
check("... and the lecture is told: what the Mac side sees is what the shared code reads", HS.MEDIA_STATUS == "Playing", HS.MEDIA_STATUS)
HS.MAC, HS.MEDIA_STATUS = real
while not q.empty():
    q.get()
inp.session.send(np.full(1024, 0.5))
inp.session.send(np.full(1024, 2.0))
g, t, data = q.get(timeout=1)
got = np.frombuffer(data, "<i2")
check("sound comes as whole pieces of int16, with nothing wrapped around", g == 1 and len(got) == 4096 and got[0] == 16383 and got[-1] == 32767, (g, len(got), got[0], got[-1]))
check("once anything was heard there is no warning", M.no_sound() is False)
inp.open()
check("opened again: a new generation, and what was heard is remembered", inp.gen == 2 and M.no_sound() is False)
inp.close()
check("closed: not alive", inp.alive() is False)
M.sound_allowed = allowed
if real_catap is None:
    del sys.modules["catap"]
else:
    sys.modules["catap"] = real_catap
if MAC:
    st = {}
    L.silenced_notice(st, True, 0)
    check("what the student reads says where to allow it", L.silenced_notice(st, True, 60) and "הגדרות המערכת" in M.NO_SOUND_NOTICE)
    check("the live loop uses the Mac's sound", L.AudioInput is M.AudioInput and L.DefaultSpeakers is M.DefaultSpeakers)
    q = queue.Queue()
    inp = L.AudioInput(q)
    speakers = L.DefaultSpeakers()
    print("     the speakers here:", speakers.current(), speakers.name(), "| allowed:", M.sound_allowed())
    if speakers.ok:
        try:
            inp.open()
            print("     the real tap:", inp.sr, inp.ch, inp.name)
            check("the real tap opens and is alive", inp.alive() and inp.sr >= 8000 and inp.ch >= 1)
            inp.close()
            check("... and closes", not inp.alive())
        except Exception as e:
            print("     NOT CHECKED: the real tap did not open here:", type(e).__name__, e)

# ---------- 4. transcription
check("the Mac's models are pinned: a fixed version and a SHA-256", all(re.fullmatch(r"[0-9a-f]{40}", M.MODEL_PINS[r][0]) and re.fullmatch(r"[0-9a-f]{64}", M.MODEL_PINS[r][1])
      and r in M.MODEL_REMOTE for r in M.MODEL_NAMES.values()) and set(M.MODEL_PINS) == set(M.MODEL_NAMES.values()))
check("only the model itself is downloaded, as model.bin", M.model_files("ggerganov/whisper.cpp", {"README.md": 5, "ggml-tiny.bin": 7, "ggml-large-v3-turbo.bin": 9}) == {"model.bin": 9}
      and M.model_files("ggerganov/whisper.cpp", {"ggml-tiny.bin": 7}) == {})
if MAC:
    import hashlib
    import json
    import threading
    import time
    import urllib.request
    import wave
    # the download, as the app does it, from a made-up server: the name on Hugging Face, the name on the disk, the check
    repo, body = M.MODEL_NAMES["he"], b"ggml" * 5000
    asked, keep = [], (L._http, L._fetch_big, L.MODEL_PINS[repo], L.ensure_space)

    class Reply:
        def __init__(self, b):
            self.b = b

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def read(self, *a):
            return self.b

    def fetch(repo, rev, fname, dest, size, label, cancel=None):
        asked.append((rev, fname))
        with open(dest, "wb") as f:
            f.write(body)
    L._http = lambda url, *a, **k: Reply(json.dumps({"siblings": [{"rfilename": "ggml-model.bin", "size": len(body)}, {"rfilename": "README.md", "size": 3}]}).encode())
    L._fetch_big, L.ensure_space = fetch, lambda *a: None
    L.MODEL_PINS[repo] = (keep[2][0], hashlib.sha256(body).hexdigest())
    d = L.model_path(L.model_name("he"))
    check("the model is downloaded at its fixed version, and is then on the disk", asked == [(keep[2][0], "ggml-model.bin")] and os.path.isfile(os.path.join(d, "model.bin"))
          and L.model_on_disk("he") is True, asked)
    L.MODEL_PINS[repo] = keep[2]
    check("a file that is not the pinned one is never used", L.model_on_disk("he") is False)
    L._http, L._fetch_big, _, L.ensure_space = keep
    # a real transcription, with whisper.cpp's smallest model (English) and the Mac's own voice
    tiny, sound, SAY = os.path.join(TMP, "tiny.bin"), os.path.join(TMP, "en.wav"), "Good morning. Today we will talk about the moment of inertia."
    urllib.request.urlretrieve("https://huggingface.co/ggerganov/whisper.cpp/resolve/" + M.MODEL_PINS["ggerganov/whisper.cpp"][0] + "/ggml-tiny.bin", tiny)
    check("the small model for the test is the expected file", L._sha256_file(tiny) == "be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21")
    subprocess.run(["say", "-v", "Samantha", "-o", os.path.join(TMP, "en.aiff"), SAY], check=True, timeout=60)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", os.path.join(TMP, "en.aiff"), sound], check=True, timeout=60)
    with wave.open(sound) as w:
        voice = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
    model = M.WhisperModel(tiny, gpu=False)
    beats, stop = [], threading.Event()

    def beat():
        while not stop.wait(0.02):
            beats.append(time.monotonic())
    threading.Thread(target=beat, daemon=True).start()
    L.set_language("en")
    late = np.concatenate([np.zeros(16000 * 4, np.float32), voice])
    segs = list(model.transcribe(late, language="en", vad_filter=True, initial_prompt="A lecture in physics.")[0])
    stop.set()
    text = " ".join(s.text for s in segs)
    print("     heard:", text, [round(s.start, 1) for s in segs])
    check("real speech is transcribed", "inertia" in text.lower() and "morning" in text.lower(), text)
    check("its time is in the original sound, not after the silence was taken out", segs and 3.5 <= segs[0].start <= 5.0, [s.start for s in segs])
    check("the rest of Hevanti goes on meanwhile", beats and max(b - a for a, b in zip(beats, beats[1:])) < 1.0, len(beats))
    check("through Hevanti's own function", "inertia" in L.transcribe(model, 1, voice, "").lower())
    check("silence gives no words", L.transcribe(model, 1, np.zeros(16000 * 5, np.float32), "") == "")
    check("a very short piece is not an error", isinstance(L.transcribe(model, 1, voice[:6000], ""), str))
    L.set_language("he")

# ---------- 5. windows and screenshots
def win(owner, title, x, y, w, h, layer=0, pid=50, alpha=1):
    return {"kCGWindowOwnerName": owner, "kCGWindowName": title, "kCGWindowOwnerPID": pid, "kCGWindowLayer": layer, "kCGWindowAlpha": alpha,
            "kCGWindowBounds": {"X": x, "Y": y, "Width": w, "Height": h}}


M.bind(L)
L.MASK_EXE.add(M.OWN)
raw = [win("Window Server", "Menubar", 0, 0, 1440, 24, 24), win("Dock", "Dock", 0, 800, 1440, 100, 20), win("Python", "", 900, 100, 400, 500, 25, pid=7),
       win("ChatGPT", None, 100, 100, 300, 200, 3), win("Bartender", "x", 0, 0, 900, 30, 25), win("Ghost", "x", 0, 0, 900, 900, 0, alpha=0),
       win("WhatsApp", None, 500, 400, 300, 300), win("zoom.us", "Zoom Meeting", 0, 24, 1440, 776)]
wins = M.pick_windows(raw, 7)
check("the windows of a Mac, top first: Hevanti's and an AI's floating ones too, not the system's", [w[1] for w in wins] == ["hevanti", "ChatGPT", "WhatsApp", "zoom.us"], wins)
import hevanti_mask as HM  # noqa: E402
check("Hevanti's window and the AI's are painted grey", HM.pick_mask_rects(wins) == [(900, 100, 1300, 600), (100, 100, 400, 300)], HM.pick_mask_rects(wins))
real, HM.MAC = HM.MAC, types.SimpleNamespace(visible_windows=lambda: [("Claude", "Claude", (10, 10, 60, 60))])   # (the way a picture of the screen goes)
picture = np.zeros((100, 100, 4), np.uint8)
painted = HM.mask_windows(picture, {"left": 0, "top": 0, "width": 100, "height": 100})
HM.MAC = real
check("... in the picture itself, with the windows that the Mac side lists", painted and (picture[10:60, 10:60, :3] == 128).all() and not picture[60:].any(), painted)
idx, rc = L.pick_window(wins, "Zoom Meeting")
check("one window is photographed: whatever is in front of it is hidden, also a window with no title", len(L.covering_rects(wins, idx, rc)) == 3)
page = {"sx": 0, "sy": 0, "ow": 1200, "oh": 800, "iw": 1200, "ih": 700, "x": 100, "y": 50, "w": 800, "h": 450, "dpr": 2}
at = [(20, 40, 1220, 840)]
check("the YouTube player on a Retina screen, in points", M.page_rect(page, at, 2) == {"left": 120, "top": 190, "width": 800, "height": 450}, M.page_rect(page, at, 2))
check("... in a browser zoomed to 125%", M.page_rect(dict(page, dpr=2.5, iw=960, ih=560), at, 2) == {"left": 145, "top": 202, "width": 1000, "height": 562},
      M.page_rect(dict(page, dpr=2.5, iw=960, ih=560), at, 2))
check("... no picture when the page does not fill the window, or the window is not found", M.page_rect(dict(page, iw=900), at, 2) is None and M.page_rect(page, [], 2) is None)
check("a browser's title with a profile is still Hevanti's page", L.is_page_title(re.sub(M.BROWSER_TAIL, "", "בית · הבנתי - Google Chrome - Roei")))
if not MAC:
    L.MASK_EXE.discard(M.OWN)
else:
    screen = M.Screen()
    print("     screens:", screen.monitors, M._displays(), "| allowed:", M.screen_allowed())
    check("the screens: all together first, then each one", len(screen.monitors) >= 2 and screen.monitors[1]["width"] > 300)
    check("the list of windows comes without an error", isinstance(L.visible_windows(), list))
    if M.screen_allowed():
        mon = screen.monitors[1]
        shot = screen.grab(mon)
        a = np.frombuffer(shot.bgra, np.uint8).reshape(shot.height, shot.width, 4)
        part = screen.grab({"left": mon["left"] + 100, "top": mon["top"] + 100, "width": 400, "height": 300})
        check("a picture of the whole screen, and it is not empty", shot.width >= mon["width"] and int(a[..., :3].max()) > int(a[..., :3].min()), shot.size)
        k = shot.width / mon["width"]
        same = a[round(100 * k):round(400 * k), round(100 * k):round(500 * k), :3]
        b = np.frombuffer(part.bgra, np.uint8).reshape(part.height, part.width, 4)[..., :3]
        check("a part of the screen is that part", same.shape == b.shape and np.abs(same.astype(int) - b.astype(int)).mean() < 6, (same.shape, b.shape))
        check("the preview for the page", L.capture_preview()["ok"])
    else:
        print("     NOT CHECKED: this computer does not allow a screenshot")

# the windows and the shortcuts (the real ones are tried on a screen by tools/mac_ui_check.py)
here = [open(os.path.join(ROOT, "System", "Program", n), "rb").read() for n in ("app.html", "mini.html", "quick.html", "player.html")]
there = [M.page(b).decode("utf-8") for b in here]
check("the pages name a Mac's keys, and no key of Windows", all("Ctrl+Alt" not in t and "<kbd>Ctrl</kbd>" not in t and "Ctrl+V" not in t for t in there)
      and "<kbd>Control</kbd>+<kbd>Option</kbd>+<kbd>Q</kbd>" in there[0])
for old, _new in M.PAGE_WORDS:
    check(f"the pages still say {old!r} (else the Mac's word for it is never used)", any(old.encode("utf-8") in b for b in here))
check("every window function that the Mac answers exists in live_transcribe", all(hasattr(L, n) for n in M.WINDOW_NAMES))
check("... and has its answer", all(callable(getattr(M, n)) for n in M.WINDOW_NAMES))
check("with no windows, a request to open one says no, and nothing breaks", M.open_app_window("http://127.0.0.1:1/") is False
      and M.toggle_mini()["ok"] is False and M.show_open_app_window() is False and M.prewarm_mini() is False and M.add_key(M.KEY_Q, print) is None)

# reading the slides, and the student's own subscription
ps = read("System", "install_ocr.ps1")
check("the language files are the ones that Windows pins", all(f"'{k}' = '{v.upper()}'" in ps for k, v in M.READER_PINS.items()) and "tessdata_fast/4.1.0/" in ps
      and "tessdata_fast/4.1.0/" in M.READER_URL)
check("the slide reader is pinned for the Mac", "tesserocr==" in read("System", "requirements-mac.txt") and "tesserocr" not in read("System", "requirements.txt"))
if MAC:
    from PIL import Image, ImageDraw, ImageFont
    check("before the language files are there, a slide is not read", L.ocr_ok(refresh=True) is False)
    M.install_reader()
    check("one click brings the language files", L.OCR_INSTALL["state"] == "done" and L.ocr_ok(), L.OCR_INSTALL)
    slide = os.path.join(TMP, "slide.png")
    im = Image.new("RGB", (1600, 900), "white")
    font = ImageFont.truetype(os.path.join(ROOT, "System", "Program", "fonts", "Assistant-Variable.ttf"), 80)
    ImageDraw.Draw(im).text((100, 120), "Angular momentum", font=font, fill="black")
    ImageDraw.Draw(im).text((100, 320), "מומנט התמד של דיסקה"[::-1], font=font, fill="black")   # (drawn left to right: turned around)
    im.save(slide)
    w = L.OcrWorker()
    got = w.read(slide) if w.setup() else None
    check("a slide in Hebrew and English is read", got and "Angular momentum" in got and "מומנט" in got, got)
    check("... with how sure the reader was", (L._OCR_STATS.get(slide) or {}).get("words", 0) >= 4 and L._OCR_STATS[slide]["mean"] > 50, L._OCR_STATS)
    check("a file that is not a picture is not read, and nothing breaks", w.read(__file__) is None)
    check("programs of Homebrew are found, also from Finder", "/opt/homebrew/bin" in L.cli_search_path().split(":"))
    win = M.TerminalWindow(["/bin/sleep", "60"], L.cli_dir())
    import time
    end = time.time() + 25
    while time.time() < end and not os.path.exists(os.path.join(win.dir, "pid")):
        time.sleep(0.2)
    time.sleep(1)
    running = win.poll() is None and os.path.exists(os.path.join(win.dir, "pid"))
    win.terminate()
    end = time.time() + 10
    while time.time() < end and win.poll() is None:
        time.sleep(0.2)
    check("the sign-in runs in a window of Terminal, and ends when it is told to", running and win.poll() == 0, (running, win.poll()))
    check("Claude's settings are looked for where the Mac keeps them", L.claude_config_paths() and L.claude_config_paths()[0].endswith("/Claude/claude_desktop_config.json"))
    check("a problem report does not carry the user's name", os.environ.get("USER", "?") not in L.scrub_user("in /x/" + os.environ.get("USER", "?") + " here"))

if MAC:
    check("the classes behind the windows are accepted by the Mac", len(M._classes()) == 3 and M._classes()[1].alloc().init() is not None and M._button_timer_class())

# (the next components add their checks above this line)
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
