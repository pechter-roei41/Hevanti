"""The commands of the pages that no other test runs (System/Program/live_transcribe.py, App.command): the glossary, the syllabus, a course as one
file, a backup, starting Hevanti twice, closing, answering a question of Hevanti, opening a folder, connecting an AI app, installing the slide
reader and the GPU libraries, reading the formulas of a lecture, the cloud copy, a picture of the screen for the settings, and the small settings.
Nothing is opened, installed, photographed or connected: windows, programs and the screen are stand-ins. Any OS, a few seconds:
  python3 tools/test_commands.py"""
import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), BZM_NO_BROWSER="1", LT_SMOOTH_CAPTURE="0")
os.environ.pop("LT_MONITOR", None)
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []
WINDOWS = os.name == "nt"


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:900]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def until(what, sec=10):
    end = time.time() + sec
    while time.time() < end and not what():
        time.sleep(0.01)
    return bool(what())


app = L.APP
opened, ran = [], []   # opened: folders and files that would open; ran: programs that would run
L.log = lambda msg: None
L.ERROR_LOG = os.path.join(TMP, "err.txt")
os.startfile = lambda p: opened.append(os.path.normpath(p))


def cmd(action, **kw):
    return app.command(dict(kw, action=action))


def setting(name):
    return L.load_settings().get(name)


def errors():
    return open(L.ERROR_LOG, encoding="utf-8").read() if os.path.exists(L.ERROR_LOG) else ""


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def lecture(course, name, *said, day="2026-12-01"):
    put(os.path.join(L.course_dir(course), name, name + ".txt"), "\n".join(
        [f"# תמלול הרצאה (עברית) - התחלה {day} 10:00 | גרסה: 2.35"] + [f"[10:00:0{i} | +0:00:0{i}] {x}" for i, x in enumerate(said, 1)] + ["# סוף: 10:30"]) + "\n")
    return f"{course}/{name}"


class swapped:
    """Stand-ins for as long as the block runs: swapped(L, name=value...)."""

    def __init__(self, where, **new):
        self.where, self.new, self.old = where, new, {}

    def __enter__(self):
        for k, v in self.new.items():
            self.old[k] = getattr(self.where, k)
            setattr(self.where, k, v)

    def __exit__(self, *a):
        for k, v in self.old.items():
            setattr(self.where, k, v)


# ------------------------------------------------------------------------------- 1. the words of a course
L.create_course("פיזיקה")
rev = app.lib_rev
r = cmd("save_glossary", course="פיזיקה", text="מומנט התמד\n newton ;Newton\n\n# הערה\nf(x,y)")
check("the glossary is saved: a term in each line, none twice, and the page gets it as it was saved", r == {"ok": True, "terms": 3, "dropped": 0, "text": "מומנט התמד\nnewton\nf(x,y)"}
      and L.read_glossary("פיזיקה") == ["מומנט התמד", "newton", "f(x,y)"] and app.lib_rev == rev + 1, r)
r = cmd("save_glossary", course="פיזיקה", text="\n".join(f"מונח {i}" for i in range(L.GLOSSARY_MAX + 5)))
check("...too many terms: the first ones are kept, and it says how many were not", r["terms"] == L.GLOSSARY_MAX == len(L.read_glossary("פיזיקה")) and r["dropped"] == 5, (r["terms"], r["dropped"]))
r = cmd("save_glossary", course="אין כזה", text="מונח")
check("...of a course that is not there: refused, and no course is made", r["ok"] is False and "לא נמצא" in r["error"] and not os.path.isdir(L.course_dir("אין כזה")), r)
cmd("save_glossary", course="פיזיקה", text="מומנט התמד\nאנרגיה")

cd = L.course_dir("פיזיקה")
put(L.syllabus_path("פיזיקה"), "נושא ראשון: מכניקה")
put(os.path.join(cd, L.SYLLABUS_ORIG + ".pdf"), "x")
lecture("פיזיקה", "ב שנייה", "ואז אנרגיה", day="2026-12-08")
lecture("פיזיקה", "א ראשונה", "היום מכניקה", "ומומנט", day="2026-12-01")
lecture("כימיה", "אחרת", "לא שייך")

# ------------------------------------------------------------------------------- 2. a whole course as one file
r = cmd("export_course", course="פיזיקה")
out = os.path.join(cd, "פיזיקה - כל ההרצאות.txt")
text = open(out, encoding="utf-8").read() if os.path.isfile(out) else ""
check("a course as one text file, in the course's folder", r == {"ok": True, "file": "פיזיקה/פיזיקה - כל ההרצאות.txt", "lectures": 2} and text, r)
order = [text.find(x) for x in ("קורס: פיזיקה. 2 הרצאות", "מונחים בקורס: מומנט התמד, אנרגיה", "נושא ראשון: מכניקה", "היום מכניקה", "ומומנט", "ואז אנרגיה")]
check("...with the glossary, the syllabus, and the lectures from the first to the last", -1 not in order and order == sorted(order) and "לא שייך" not in text, (order, text[:500]))
check("...and its folder is opened", opened == ([os.path.normpath(cd)] if WINDOWS else []), opened)
del opened[:]
os.remove(out)
os.mkdir(out)   # (stands for a file that cannot be written)
r = cmd("export_course", course="פיזיקה")
check("...the file cannot be written: it says so, and nothing opens", r["ok"] is False and "לא הצלחתי לשמור" in r["error"] and not opened, r)
os.rmdir(out)
r = cmd("export_course", course="אין כזה")
check("...a course that is not there", r["ok"] is False and "לא נמצא" in r["error"], r)

there_before = set(os.listdir(cd))
r = cmd("delete_syllabus", course="פיזיקה")
check("the syllabus is deleted, with its original file, and nothing else of the course", r == {"ok": True} and L.read_syllabus("פיזיקה") == ""
      and there_before - set(os.listdir(cd)) == {L.SYLLABUS_NAME, L.SYLLABUS_ORIG + ".pdf"}, (there_before, os.listdir(cd)))
check("...and when there is none (or no such course), nothing happens", cmd("delete_syllabus", course="פיזיקה") == cmd("delete_syllabus", course="אין כזה") == {"ok": True})

# ------------------------------------------------------------------------------- 3. a backup
check("before any backup: idle", cmd("backup_status") == {"ok": True, "state": "idle"}, cmd("backup_status"))
gate, made, real_backup = threading.Event(), [], L.backup_library


def slow_backup():
    made.append(1)
    gate.wait(10)
    return real_backup(os.path.join(TMP, "מסמכים"))


with swapped(L, backup_library=slow_backup), swapped(subprocess, Popen=lambda args, **k: ran.append(args)):
    r = [cmd("backup_library"), cmd("backup_library"), cmd("backup_status")]
    check("a backup runs in the background, and a second press does not start another", r == [{"ok": True, "state": "running"}] * 3 and until(lambda: made) and made == [1], (r, made))
    gate.set()
    until(lambda: cmd("backup_status")["state"] != "running")
    st = cmd("backup_status")
    until(lambda: ran or not WINDOWS)
with zipfile.ZipFile(st["path"]) as z:
    inside = z.namelist()
check("...then it is done: where it is, how many files, and the lectures are in it", st["state"] == "done" and st["ok"] and st["skipped"] == 0 and st["files"] == len(inside)
      and any(n.endswith("א ראשונה.txt") for n in inside), (st, inside))
check("...and its folder opens on it", ran == ([["explorer.exe", "/select," + st["path"]]] if WINDOWS else []), ran)
del ran[:]
with swapped(L, backup_library=lambda: {"ok": False, "error": "אין מקום"}), swapped(subprocess, Popen=lambda args, **k: ran.append(args)):
    cmd("backup_library")
    until(lambda: cmd("backup_status")["state"] != "running")
    st = cmd("backup_status")
check("a backup that fails: the page gets the reason, and no folder opens", st["state"] == "error" and st["ok"] is False and st["error"] == "אין מקום" and not ran, (st, ran))

# ------------------------------------------------------------------------------- 4. Hevanti is started again while it runs
front, starts = {"app": False, "quick": False}, []
asked = []


def there(which):
    def f():
        asked.append(which)
        return front[which]
    return f


stand_ins = dict(show_open_app_window=there("app"), quick_window_to_front=there("quick"), open_start_window=lambda link, act=None: (starts.append(act), "quick")[1])
app.url = "http://127.0.0.1:1/"
with swapped(L, **stand_ins):
    check("started again with no browser (a test): nothing opens", cmd("relaunch") == {"ok": True, "opened": False} and not starts and not asked, starts)
    del os.environ["BZM_NO_BROWSER"]
    r = cmd("relaunch")
    check("Hevanti is started again and nothing is open: what opens at a start opens", r == {"ok": True, "opened": True} and starts == [{"kind": "home"}], (r, starts))
    r = cmd("relaunch", view="rec", kind="link")
    check("...from a recording's link: on the recordings", r == {"ok": True, "opened": True} and starts[1:] == [{"kind": "link", "view": "rec"}], starts)
    del starts[:], asked[:]
    front["quick"] = True
    r = cmd("relaunch")
    check("the quick-start window is open: it comes to the front, no second window", r == {"ok": True, "opened": True, "reused": True} and not starts, (r, starts))
    r = cmd("relaunch", view="rec")
    check("...but a recording needs the app", r == {"ok": True, "opened": True} and starts == [{"kind": "home", "view": "rec"}], (r, starts))
    del starts[:]
    front["app"] = True
    views, n = [], app.go["n"]
    for s in (None, dict(kind="live"), dict(kind="live", yt={"id": "x"}), dict(kind="rec"), dict(kind="live", done=True), dict(kind="rec", detached=True)):
        app.session = s and types.SimpleNamespace(**dict({"yt": None, "done": False}, **s))
        r = cmd("relaunch")
        views.append(app.go["view"] if r == {"ok": True, "opened": True, "reused": True} else r)
    app.session = types.SimpleNamespace(kind="live", yt=None, done=False)
    cmd("relaunch", view="rec")
    views.append(app.go["view"])
    app.session = None
    check("the app is open: it comes to the front on the lecture that runs, or at home", views == ["home", "live", "yt", "player", "home", "home", "rec"] and app.go["n"] == n + 7 and not starts, (views, app.go))
    os.environ["BZM_NO_BROWSER"] = "1"

# ------------------------------------------------------------------------------- 5. a question of Hevanti to the student, and closing
got = []
for answer in ("סיסמה 1", None):
    t = threading.Thread(target=lambda: got.append(L.ask_user("מה הסיסמה?", secret=True)), daemon=True)
    t.start()
    until(lambda: app.question)
    q = app.state()["question"]
    cmd("answer", id="אחרת", value="לא זו")
    time.sleep(0.3)
    waits = t.is_alive()
    r = cmd("answer", id=q["id"], value=answer)
    t.join(5)
    got.append((q["text"], q["secret"], waits, r, app.state()["question"]))
check("Hevanti asks something on the page, and gets the answer of that question only", got[0] == "סיסמה 1" and got[1] == ("מה הסיסמה?", True, True, {"ok": True}, None), got)
check("...cancelled: an empty answer", got[2] == "" and got[3][2:] == (True, {"ok": True}, None), got)
app.answers.clear()
check("closing Hevanti", not app.quit_evt.is_set() and cmd("quit") == {"ok": True} and app.quit_evt.is_set())
app.quit_evt.clear()

# ------------------------------------------------------------------------------- 6. opening a folder
if WINDOWS:
    del opened[:]
    f = "פיזיקה/א ראשונה"
    here = os.path.join(cd, "א ראשונה")
    asks = [({}, L.DATA_DIR), ({"what": "lib"}, L.LIB_DIR), ({"what": "videos"}, L.VIDEO_DIR), ({"what": "folder", "f": f}, here), ({"what": "file", "f": f}, os.path.join(here, "א ראשונה.txt")),
            ({"what": "course", "f": "פיזיקה"}, cd)]
    rs = [cmd("open_folder", **kw) for kw, _ in asks]
    check("a folder opens: Hevanti's, the lectures, the videos, a lecture, its transcript, a course", rs == [{"ok": True}] * 6 and opened == [os.path.normpath(p) for _, p in asks], opened)
    del opened[:]
    for kw in ({"what": "folder", "f": "../../x"}, {"what": "file", "f": "C:/Windows/win.ini"}, {"what": "course", "f": "אין כזה"}, {"what": "C:/Windows"}):
        cmd("open_folder", **kw)
    check("...anything else opens the lectures' folder, never a place outside it", opened == [os.path.normpath(L.LIB_DIR)] * 4, opened)
    with swapped(os, startfile=lambda p: 1 / 0):
        r = cmd("open_folder", what="lib")
    check("...Windows cannot open it: no error on the page, a line in the log", r == {"ok": True} and "ZeroDivisionError" in errors(), errors()[-300:])

# ------------------------------------------------------------------------------- 7. connecting an AI app, the cloud copy
sets = []


def setter(name, ok=True):
    return lambda on: (sets.append((name, on)), {"ok": ok} if ok else {"ok": False, "error": "לא מותקן"})[1]


with swapped(L, claude_set=setter("claude"), chatgpt_set=setter("chatgpt", ok=False), gemini_set=setter("gemini"), connect_status=lambda: {"מצב": len(sets)}):
    app._connect_at = time.time()
    r = cmd("connect", app="claude")
    check("connecting Claude: done, what to do next, and the new state", r == {"ok": True, "status": {"מצב": 1}, "next": L.CONNECT_NEXT["claude"]} and sets == [("claude", True)], (r, sets))
    check("...and the page reads the state again", app._connect_at == 0.0 and app.state()["connect"] == {"מצב": 1}, app._connect_at)
    r = cmd("disconnect", app="gemini")
    check("disconnecting: it says to open the app again", r["ok"] and "החיבור הוסר" in r["next"] and "Gemini" in r["next"] and sets[-1] == ("gemini", False), (r, sets))
    r = cmd("connect", app="chatgpt")
    check("...it did not work: the reason, and no next step", r == {"ok": False, "error": "לא מותקן", "status": {"מצב": 3}}, r)
    r = [cmd("connect", app=x) for x in ("אחר", "", None)]
    check("...an app that is not known: refused", all(x["ok"] is False for x in r) and len(sets) == 3, r)

cloud, other = os.path.join(TMP, "Google Drive"), os.path.join(TMP, "סתם")
os.mkdir(cloud)
os.mkdir(other)
told = []
mirror = types.SimpleNamespace(start=lambda: told.append("start"), lectures_changed=lambda: told.append("lectures"), now_changed=told.append)
with swapped(L, find_cloud_folders=lambda: [("Google Drive", cloud)], MIRROR=mirror):
    r = [cmd("set_mirror", path=other), cmd("set_mirror", path=os.path.join(TMP, "אין"))]
    check("the cloud copy, to a folder that is not a cloud folder or is not there: refused", [x["ok"] for x in r] == [False, False] and not told and not setting("mirror"), (r, told))
    r = cmd("set_mirror", path=cloud)
    check("...to a cloud folder of this computer: on, and everything is copied", r["ok"] and r["mirror"] == cloud == setting("mirror") and told[:2] == ["start", "lectures"] and set(told[2:]) == set(L.course_names()), (r, told))
    r = cmd("set_mirror", path="")
    check("...and off", r == {"ok": True, "mirror": ""} and setting("mirror") == "", r)

# ------------------------------------------------------------------------------- 8. installing: the slide reader, the GPU libraries
result = {"code": 0, "gate": None}


def run_program(args, **k):
    ran.append(args)
    if result["gate"]:
        result["gate"].wait(10)
    return types.SimpleNamespace(returncode=result["code"], stdout="", stderr="Access denied" if result["code"] else "")


del ran[:]
reads = [False]
with swapped(subprocess, run=run_program), swapped(L, find_tesseract=lambda *a: "tesseract" if reads[0] else None, ocr_config=lambda exe: True):
    L.OCR_INSTALL.update(state="", msg="", ok=None)
    r = cmd("check_ocr")
    until(lambda: L.OCR_INSTALL["ok"] is not None)
    check("the settings ask whether the slides can be read: checked in the background", r["ok"] and set(r["ocr"]) == {"ok", "checked", "state", "msg"} and L.ocr_public() == {"ok": False, "checked": True, "state": "", "msg": ""}, (r, L.ocr_public()))
    if WINDOWS:
        result["gate"] = threading.Event()
        r = [cmd("install_ocr"), cmd("install_ocr")]
        until(lambda: ran)
        check("installing the slide reader: it runs once, also when pressed twice", all(x["ok"] and x["ocr"]["state"] == "installing" for x in r) and len(ran) == 1 and ran[0][-1].endswith("install_ocr.ps1"), (r, ran))
        reads[0] = True
        result["gate"].set()
        until(lambda: L.OCR_INSTALL["state"] != "installing")
        check("...then the slides can be read", L.ocr_public() == {"ok": True, "checked": True, "state": "done", "msg": ""}, L.ocr_public())
        result.update(code=1, gate=None)
        cmd("install_ocr")
        until(lambda: L.OCR_INSTALL["state"] != "installing")
        check("...a failed install says why, in words", L.OCR_INSTALL["state"] == "failed" and L.OCR_INSTALL["msg"] and "Access denied" in errors(), L.OCR_INSTALL)
    del ran[:]
    result.update(code=0, gate=threading.Event())
    r = [cmd("install_gpu"), cmd("install_gpu")]
    until(lambda: ran)
    check("installing the GPU libraries: once, only the exact versions that Hevanti lists", all(x["ok"] and x["gpu"]["state"] == "installing" for x in r) and len(ran) == 1
          and any(str(x).endswith("requirements-gpu.txt") for x in ran[0]) and "--require-hashes" in ran[0], (r, ran))
    result["gate"].set()
    until(lambda: L.GPU["state"] != "installing")
    check("...and it says when it is done", L.gpu_public()["state"] == "done", L.gpu_public())
    result.update(code=1, gate=None)
    cmd("install_gpu")
    until(lambda: L.GPU["state"] != "installing")
    check("...or that it failed", L.GPU["state"] == "failed" and L.GPU["msg"], L.GPU)
L.GPU.update(state="", msg="")

# ------------------------------------------------------------------------------- 9. the formulas of a whole lecture
queue = []
reader = types.SimpleNamespace(on=False, status=lambda: {"on": reader.on}, q=types.SimpleNamespace(put=queue.append))
f = "פיזיקה/א ראשונה"
shots = os.path.join(cd, "א ראשונה", L.SLIDES_NAME)
for n in ("10-00-03.jpg", "10-00-01.jpg", "10-00-02.png", "הערות.txt"):
    put(os.path.join(shots, n), "x")
with swapped(L, math_reader=lambda: reader, read_math=lambda sd: {"10-00-01.jpg": "$x$"}):
    r = cmd("math_lecture", f=f)
    check("reading the formulas of a lecture while it is off in the settings: it says where to turn it on", r["ok"] is False and "כבויה" in r["error"] and not queue, r)
    reader.on = True
    r = cmd("math_lecture", f=f)
    check("...on: every slide that was not read yet, in order", r == {"ok": True, "queued": 2} and [os.path.basename(p) for p in queue] == ["10-00-02.png", "10-00-03.jpg"], (r, queue))
    r = cmd("math_lecture", f="פיזיקה/אין")
    check("...a lecture that is not there", r["ok"] is False and "לא נמצאה" in r["error"], r)

# ------------------------------------------------------------------------------- 10. what to photograph: the windows, and a picture of the screen
zoom, small = (0, 0, 800, 600), (0, 0, 150, 100)
with swapped(L, visible_windows=lambda: [("Zoom Meeting", "C:/x/Zoom.exe", zoom), ("Claude", "claude.exe", zoom), ("קטן", "a.exe", small), ("Zoom Meeting", "Zoom.exe", zoom), ("מצגת", "", zoom)]):
    r = cmd("capture_windows")
check("the windows to choose from: each once, not an AI's, not tiny ones", r == {"ok": True, "windows": [{"title": "Zoom Meeting", "app": "Zoom"}, {"title": "מצגת", "app": ""}]}, r)
with swapped(L, visible_windows=lambda: 1 / 0):
    r = cmd("capture_windows")
check("...Windows does not say which are open: an empty list", r == {"ok": True, "windows": []}, r)

from PIL import Image  # noqa: E402
W, H = 2200, 1000
fake, waited = types.ModuleType("mss"), []


class Screen:
    monitors = [{"left": 0, "top": 0, "width": W, "height": H}] * 2

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def grab(self, area):
        return types.SimpleNamespace(size=(area["width"], area["height"]), bgra=bytes((200, 100, 50, 255)) * (W * H))


class Clock:
    def __getattr__(self, name):
        return getattr(time, name)

    def sleep(self, sec):
        waited.append(sec)


fake.MSS = Screen
sys.modules["mss"] = fake
with swapped(L, time=Clock()):
    r = [cmd("capture_preview", delay=d) for d in (3, None, 99, -5)]
im = Image.open(io.BytesIO(base64.b64decode(r[0].get("image", "").split(",")[-1])))
red, green, blue = im.convert("RGB").getpixel((5, 5))
check("a picture of the screen for the settings: small, in the right colours", r[0]["ok"] and (r[0]["w"], r[0]["h"]) == im.size == (1100, 500) and abs(red - 50) < 6 and abs(green - 100) < 6 and abs(blue - 200) < 6, (r[0].get("w"), im.size, red, green, blue))
check("...after the seconds that were asked for, at most 10", waited == [3, 0, 10, 0], waited)
Screen.grab = lambda self, area: 1 / 0
r = cmd("capture_preview")
check("...the screen cannot be photographed: it says so", r == {"ok": False, "error": "לא הצלחתי לצלם את המסך."}, r)

# ------------------------------------------------------------------------------- 11. the small settings
alpha = []
with swapped(L, _mini_user32=lambda: "u", _find_mini=lambda u: 77, _mini_alpha=lambda u, h, pct: alpha.append((h, pct))):
    r = [cmd("mini_opacity", value=v) for v in (70, "45", 5, 400)]
    check("how see-through the small window is: 30-100, at once and for the next time", [x["opacity"] for x in r] == [70, 45, 30, 100] and setting("mini_opacity") == 100
          and alpha == ([(77, 70), (77, 45), (77, 30), (77, 100)] if WINDOWS else []), (r, alpha))
    r = [cmd("mini_opacity", value=v) for v in (None, "x")]
    check("...something that is not a number: refused, and the setting stays", all(x["ok"] is False for x in r) and setting("mini_opacity") == 100, r)
r = [cmd("mini_btn_corner", corner=c) for c in ("tl", "אמצע", None)]
check("the corner of the round button: only one of the four", [x["ok"] for x in r] == [True, False, False] and setting("mini_btn_corner") == "tl", (r, setting("mini_btn_corner")))
r = [cmd("ui_theme", theme=t)["theme"] for t in ("dark", "light", "כחול", "")]
check("light, dark, or like Windows", r == ["dark", "light", "", ""] and setting("theme") == "", r)
cmd("ui_theme", theme="dark")
got = []
for action, name in (("mini_auto", "mini_open_start"), ("check_updates", "check_updates"), ("math_every", "math_every_slide"), ("live_panel", "live_panel"), ("quick_start", "quick_start")):
    got.append([cmd(action, on=True), setting(name), cmd(action, on=False), setting(name)])
check("on and off: the small window at a lecture's start, updates, every slide to Gemini, the side panel, the quick start", got == [[{"ok": True}, True, {"ok": True}, False]] * 5, got)
check("...and one setting does not touch another", (setting("theme"), setting("mini_opacity"), setting("mini_btn_corner")) == ("dark", 100, "tl"), L.load_settings())
moves = []
with swapped(L, toggle_mini=lambda hide_only=False, show_only=False: (moves.append((hide_only, show_only)), {"ok": True})[1]):
    r = [cmd(x) for x in ("toggle_mini", "hide_mini", "show_mini")]
check("the small window: show or hide, only hide, only show", r == [{"ok": True}] * 3 and moves == [(False, False), (True, False), (False, True)], moves)
check("a command that is not known: refused", [cmd(x) for x in ("אחרת", None)] == [{"ok": False, "error": "פקודה לא מוכרת"}] * 2)
with open(L.SETTINGS_FILE, encoding="utf-8") as h:
    check("the settings file is whole", json.load(h).get("theme") == "dark")

print("\n" + ("all passed" if not fails else f"{len(fails)} failed: {fails}"))
sys.stdout.flush()
os._exit(1 if fails else 0)
