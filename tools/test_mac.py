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

# (the next components add their checks above this line)
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
