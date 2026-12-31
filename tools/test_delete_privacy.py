"""The commands that delete, move and hide, sent the way the pages send them (App.command): slide pictures deleted for good, the pause
and the choice of what is photographed, and deleting, moving and renaming lectures and courses. Nothing here touches the real
library, the Recycle Bin, the screen or the sound. Any OS, a few seconds:
  python3 tools/test_delete_privacy.py"""
import os
import shutil
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), BZM_NO_BROWSER="1")
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import numpy as np  # noqa: E402
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

L.ERROR_LOG = os.path.join(TMP, "error_log.txt")
L.log = lambda *a, **k: None
app = L.APP
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:400]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def cmd(action, **d):
    return app.command(dict(d, action=action))


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


PRIVATE = b"a private picture"


def lecture(course, name, shots=()):
    """A finished lecture with pictures, a line in the transcript for each, and the text read from each."""
    L.create_course(course)
    d = os.path.join(L.course_dir(course), name)
    sd = os.path.join(d, L.SLIDES_NAME)
    os.makedirs(sd)
    with open(L.lecture_txt(d), "w", encoding="utf-8") as f:
        f.write("# תמלול\n[09:00:01 | +0:00:01] שלום\n" + "".join(f"[09:00:02 | +0:00:02] [צילום מסך: {L.SLIDES_NAME}/{n}]\n" for n in shots)
                + "[09:00:03 | +0:00:03] להתראות\n")
    for n in shots:
        with open(os.path.join(sd, n), "wb") as f:
            f.write(PRIVATE)
        L._write_ocr(os.path.join(sd, n), "text of " + n)
    return d


def pictures(d):
    return sorted(n for n in os.listdir(os.path.join(d, L.SLIDES_NAME)) if n.endswith((".jpg", ".png")))


def rel(d, shot):
    return L.lib_rel(d) + "/" + L.SLIDES_NAME + "/" + shot


def recording(d, items=()):
    """The lecture in folder d is being recorded right now, and these (time, text) are what was said and photographed."""
    app.session = types.SimpleNamespace(done=False, kind="live", transcript=L.lecture_txt(d), stop=threading.Event())
    app.live = types.SimpleNamespace(yt=False, lock=threading.Lock(), all=list(items))


def nothing_runs():
    app.session = app.live = None


# ---------------------------------------------------------------------------------------- 1. deleting pictures of a finished lecture
d = lecture("פרטיות", "אחת", ("a.jpg", "b.jpg", "c.png"))
rev = app.lib_rev
r = cmd("delete_shot", p=rel(d, "a.jpg"))
txt, texts = read(L.lecture_txt(d)), L.read_ocr(os.path.join(d, L.SLIDES_NAME))
check("one picture: it is deleted, and only it", r == {"ok": True, "deleted": 1} and pictures(d) == ["b.jpg", "c.png"], (r, pictures(d)))
check("...its line leaves the transcript, and the other lines stay", "a.jpg" not in txt and "b.jpg" in txt and "c.png" in txt and "שלום" in txt and "להתראות" in txt, txt)
check("...the text that was read from it is forgotten too, and only that", sorted(texts) == ["b.jpg", "c.png"], texts)
check("...and the pages are told that the library changed", app.lib_rev > rev, (rev, app.lib_rev))
r = cmd("delete_shot", p=rel(d, "a.jpg"))
check("the same picture again: the answer says that nothing was deleted", r["ok"] is False and r.get("error"), r)
outside = os.path.join(TMP, "outside", L.SLIDES_NAME, "p.jpg")   # (it looks just like a lecture's picture, but is not in the library)
os.makedirs(os.path.dirname(outside))
with open(outside, "wb") as f:
    f.write(PRIVATE)
bad = ["", None, os.path.relpath(outside, L.LIB_DIR), os.path.relpath(outside, L.LIB_DIR).replace("\\", "/"), outside, rel(d, "../אחת.txt"), L.lib_rel(d) + "/אחת.txt"]
got = [cmd("delete_shot", p=p)["ok"] for p in bad]
check("a path that is not a slide of a lecture deletes nothing", got == [False] * len(bad) and os.path.isfile(outside) and os.path.isfile(L.lecture_txt(d))
      and pictures(d) == ["b.jpg", "c.png"], (got, pictures(d)))
other = lecture("פרטיות", "שתיים", ("a.jpg",))
note = os.path.join(d, L.SLIDES_NAME, "notes.txt")
with open(note, "w", encoding="utf-8") as f:
    f.write("of the student")
r = cmd("delete_lecture_shots", f=L.lib_rel(d))
txt = read(L.lecture_txt(d))
check("all the pictures of a lecture: none is left, no line about them and no text of them", r == {"ok": True, "deleted": 2} and pictures(d) == []
      and "צילום מסך" not in txt and L.read_ocr(os.path.join(d, L.SLIDES_NAME)) == {}, (r, pictures(d), txt))
check("...the words, another file in the folder and the other lecture are not touched", "שלום" in txt and "להתראות" in txt and os.path.isfile(note)
      and pictures(other) == ["a.jpg"] and "a.jpg" in read(L.lecture_txt(other)), (txt, pictures(other)))
r1, r2 = cmd("delete_lecture_shots", f=L.lib_rel(d)), cmd("delete_lecture_shots", f="פרטיות/אין כזו")
check("no pictures left, or no such lecture: an answer with a reason", r1["ok"] is False and r1.get("error") and r2["ok"] is False and "לא נמצאה" in r2["error"], (r1, r2))

# ---------------------------------------------------------------------------------------- 2. ...and of the lecture that is being recorded
nothing_runs()
r = cmd("delete_shots_recent", minutes=5)
check("the last minutes, with no lecture running: refused with a reason", r["ok"] is False and "אין הרצאה חיה" in r["error"], r)
d = lecture("פרטיות", "חיה", ("old.jpg", "new.jpg", "now.jpg"))
now = time.time()
shot = lambda ago, n: (now - ago, f"[צילום מסך: {rel(d, n)}]")
said = [shot(1200, "old.jpg"), (now - 240, "שלום"), shot(120, "new.jpg"), shot(5, "now.jpg")]
raw = lambda n: open(os.path.join(d, L.SLIDES_NAME, n), "rb").read() if os.path.isfile(os.path.join(d, L.SLIDES_NAME, n)) else b""
recording(d, said)
before = read(L.lecture_txt(d))
r = cmd("delete_shots_recent", minutes=5)
check("the last 5 minutes: the two new pictures are gone, the old one stays", r == {"ok": True, "deleted": 2} and raw("old.jpg") == PRIVATE
      and PRIVATE not in raw("new.jpg") and PRIVATE not in raw("now.jpg"), (r, pictures(d)))
check("...grey pictures are in their place, and the transcript that is being written is not touched", pictures(d) == ["new.jpg", "now.jpg", "old.jpg"]
      and read(L.lecture_txt(d)) == before, pictures(d))
check("...and the text read from them is forgotten", sorted(L.read_ocr(os.path.join(d, L.SLIDES_NAME))) == ["old.jpg"], L.read_ocr(os.path.join(d, L.SLIDES_NAME)))
r = cmd("delete_shots_recent", minutes=1440)
check("'all of this lecture' (1440 minutes) takes the old one too", r["ok"] and PRIVATE not in raw("old.jpg"), r)
app.live.yt = True
r = cmd("delete_shots_recent", minutes=5)
check("a video is not a live lecture: refused", r["ok"] is False, r)
nothing_runs()

# ...a picture that another program holds is not deleted: it is tried again, and then it is said (26.12.2026: "2 pictures deleted", and one stayed)
real_remove, real_grey, tries = os.remove, L.grey_picture, []


def holding(names, times=10 ** 6):
    """These pictures are held by another program for the first `times` tries; the real delete after that."""
    del tries[:]

    def refuse(p, act):
        if os.path.basename(p) in names:
            tries.append(p)
            if len(tries) <= times:
                raise PermissionError(13, "held", p)
        return act(p)
    os.remove, L.grey_picture = (lambda p: refuse(p, real_remove)), (lambda p: refuse(p, real_grey))


d = lecture("פרטיות", "תפוסה", ("a.jpg", "b.jpg", "c.jpg", "d.jpg"))
sd = os.path.join(d, L.SLIDES_NAME)
try:
    holding(["b.jpg"], times=2)
    r = cmd("delete_shot", p=rel(d, "b.jpg"))
    check("a picture held for a moment is tried again and deleted", r == {"ok": True, "deleted": 1} and pictures(d) == ["a.jpg", "c.jpg", "d.jpg"], (r, pictures(d)))
    holding(["c.jpg"])
    r = cmd("delete_lecture_shots", f=L.lib_rel(d))
    txt = read(L.lecture_txt(d))
    check("all the pictures, one of them held: the answer says that one was not deleted", r == {"ok": True, "deleted": 2, "held": 1} and pictures(d) == ["c.jpg"], (r, pictures(d)))
    check("...it keeps its line and its text, and the others lose theirs", "c.jpg" in txt and "a.jpg" not in txt and "d.jpg" not in txt and sorted(L.read_ocr(sd)) == ["c.jpg"], txt)
    r = cmd("delete_shot", p=rel(d, "c.jpg"))
    check("only a held picture: it says so, and not that there are no pictures", r["ok"] is False and r["error"] == "הצילום לא נמחק, אולי הוא פתוח בתוכנה אחרת. סגרו אותה ונסו שוב.", r)
    d = lecture("פרטיות", "חיה ותפוסה", ("a.jpg", "b.jpg"))
    recording(d, [(time.time() - 5, f"[צילום מסך: {rel(d, n)}]") for n in ("a.jpg", "b.jpg")])
    holding(["a.jpg", "b.jpg"])
    r = cmd("delete_shots_recent", minutes=5)
    check("the same while recording, with two of them", r["ok"] is False and r["error"] == "הצילומים לא נמחקו, אולי הם פתוחים בתוכנה אחרת. סגרו אותה ונסו שוב."
          and pictures(d) == ["a.jpg", "b.jpg"], r)
finally:
    os.remove, L.grey_picture = real_remove, real_grey
    nothing_runs()
if os.name == "nt":   # (Windows itself refuses to delete an open file)
    d = lecture("פרטיות", "פתוחה", ("a.jpg", "b.jpg"))
    with open(os.path.join(d, L.SLIDES_NAME, "b.jpg"), "rb"):
        r = cmd("delete_lecture_shots", f=L.lib_rel(d))
    check("a picture that is really open", r == {"ok": True, "deleted": 1, "held": 1} and pictures(d) == ["b.jpg"], (r, pictures(d)))


# ---------------------------------------------------------------------------------------- 3. the pause: nothing is looked at, nothing is saved
class Screen:
    """A made-up screen: every look gives another picture, and is counted."""
    looks = 0

    def __init__(self, sct):
        pass

    def grab(self, area):
        Screen.looks += 1
        a = np.random.default_rng(Screen.looks).integers(0, 255, (360, 640, 4), dtype=np.uint8)
        return types.SimpleNamespace(bgra=a.tobytes(), height=360, width=640, size=(640, 360))

    def close(self):
        pass


class Sct:
    monitors = [{"left": 0, "top": 0, "width": 640, "height": 360}] * 2

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def watch(turns=6):
    """The screen watcher goes round `turns` times, and a question asks for a picture in the middle -> (looks at the screen, pictures saved)."""
    folder = tempfile.mkdtemp()
    w = L.ScreenWatcher(folder, "c/l", time.time(), lambda x: None)
    n = [0]

    def idle():   # (no waiting: the next turn at once)
        n[0] += 1
        if n[0] == turns // 2:
            w.request_snapshot()
        if n[0] >= turns:
            w.stop_evt.set()
    w._idle, Screen.looks = idle, 0
    w.run()
    sd = os.path.join(folder, L.SLIDES_NAME)
    return Screen.looks, len(os.listdir(sd))


_mss = types.ModuleType("mss")
_mss.mss, _mss.tools = lambda *a, **k: Sct(), types.ModuleType("mss.tools")
real = {k: getattr(L, k) for k in ("SmoothGrab", "mask_windows", "lecture_monitor", "ocr_add")}
had = {k: sys.modules.get(k) for k in ("mss", "mss.tools")}
sys.modules.update({"mss": _mss, "mss.tools": _mss.tools})
L.SmoothGrab, L.mask_windows, L.lecture_monitor, L.ocr_add = Screen, lambda *a, **k: False, lambda mons, force=False: mons[1], lambda p: None
try:
    looks, saved = watch()
    check("(photographing: the watcher looks at the made-up screen and saves)", looks > 0 and saved > 0, (looks, saved))
    r = cmd("capture_pause", on=True)
    looks, saved = watch()
    check("paused: the screen is not looked at even once, and nothing is saved, also when a question asks for a picture",
          r == {"ok": True, "paused": True} and (looks, saved) == (0, 0), (r, looks, saved))
    r = cmd("capture_pause", on=False)
    looks, saved = watch()
    check("photographing again: it goes on", r == {"ok": True, "paused": False} and looks > 0 and saved > 0, (r, looks, saved))
finally:
    for k, v in real.items():
        setattr(L, k, v)
    for k, v in had.items():
        if v is None:
            sys.modules.pop(k, None)
        else:
            sys.modules[k] = v
got = [cmd("capture_pause")["paused"], cmd("capture_pause")["paused"]]
check("the pause button with no choice in it: it flips each time", got == [True, False], got)

# ---------------------------------------------------------------------------------------- 4. what is photographed
r = cmd("capture_set", mode="region", window="  Zoom Meeting  ", region=[0.9, 0.1, 0.1, 0.8], blur=[[0, 0, 0.5, 0.1], "junk", [0.2, 0.2, 0.2, 0.2]])
want = {"mode": "region", "window": "Zoom Meeting", "region": [0.1, 0.1, 0.9, 0.8], "blur": [[0, 0, 0.5, 0.1]]}
have = {k: r["capture"][k] for k in want}
check("the choice of what to photograph and what to hide is kept (a box with no size, or that is not a box, is dropped)", r["ok"] and have == want, r)
again = L.CaptureControl().public()
check("...also after Hevanti is started again", {k: again[k] for k in want} == want, again)
cmd("capture_pause", on=True)
check("...but a pause is not: the next start photographs", L.CaptureControl().public()["paused"] is False)
cmd("capture_pause", on=False)
r = cmd("capture_set", mode="no such mode")
check("an unknown choice changes nothing", {k: r["capture"][k] for k in want} == want, r)
r = cmd("capture_set", blur=[])
check("the hidden parts can be cleared, and the rest stays", r["capture"]["blur"] == [] and r["capture"]["mode"] == "region", r)
cmd("capture_set", mode="screen", window="", region=None)

# ---------------------------------------------------------------------------------------- 5. deleting, moving and renaming a lecture
bin_ = []


def fake_bin(path):
    bin_.append(path)
    shutil.rmtree(path)
    return "bin"


real_bin, L.to_recycle_bin = L.to_recycle_bin, fake_bin
C, C2 = "קורס א", "קורס ב"
d1, d2 = lecture(C, "אחת", ("a.jpg",)), lecture(C, "שתיים")
r = cmd("delete_lecture", f=L.lib_rel(d1))
check("delete a lecture: that one goes to the Recycle Bin, and only it", r["ok"] and r.get("where") == "bin" and bin_ == [d1] and os.path.isfile(L.lecture_txt(d2)), (r, bin_))
r = [cmd("delete_lecture", f=f)["ok"] for f in ("", None, C, C + "/אין כזו", "../data")]
check("a lecture that does not exist, a course, or a folder outside: nothing is deleted", r == [False] * 5 and bin_ == [d1], (r, bin_))
recording(d2)
got = [cmd("delete_lecture", f=L.lib_rel(d2)), cmd("rename_lecture", f=L.lib_rel(d2), name="אחר"), cmd("move_lecture", f=L.lib_rel(d2), course=C2),
       cmd("delete_course", course=C), cmd("rename_course", course=C, name="אחר")]
check("the lecture that is being recorded, and its course, cannot be deleted, renamed or moved", [x["ok"] for x in got] == [False] * 5
      and all("עכשיו" in x["error"] for x in got) and os.path.isfile(L.lecture_txt(d2)) and bin_ == [d1], got)
nothing_runs()
L.create_course(C2)
r = cmd("move_lecture", f=L.lib_rel(d2), course=C2)
moved = os.path.join(L.course_dir(C2), "שתיים")
check("move a lecture: it is in the other course, whole, and not in the old one", r == {"ok": True, "f": C2 + "/שתיים"} and "שלום" in read(L.lecture_txt(moved))
      and not os.path.exists(d2), r)
r = cmd("rename_lecture", f=C2 + "/שתיים", name="שם חדש")
named = os.path.join(L.course_dir(C2), "שם חדש")
check("rename a lecture: the folder and the transcript have the new name", r == {"ok": True, "f": C2 + "/שם חדש"} and "שלום" in read(L.lecture_txt(named))
      and not os.path.exists(moved), r)
r = cmd("rename_lecture", f=C2 + "/שם חדש", name="  ")
check("...an empty name is refused", r["ok"] is False and os.path.isfile(L.lecture_txt(named)), r)

# ---------------------------------------------------------------------------------------- 6. renaming and deleting a course
L.save_settings(course=C2)
rev = app.lib_rev
r = cmd("rename_course", course=C2, name="קורס ג")
new = L.course_dir("קורס ג")
check("rename a course: its lectures are under the new name, whole", r == {"ok": True, "name": "קורס ג"} and "שלום" in read(os.path.join(new, "שם חדש", "שם חדש.txt"))
      and not os.path.exists(L.course_dir(C2)), r)
check("...it is still the chosen course, and the pages are told", L.load_settings().get("course") == "קורס ג" and app.lib_rev > rev, L.load_settings().get("course"))
lecture(C, "שלוש")
loose = lecture(L.NO_COURSE, "בלי קורס")
L.save_settings(course=C)
got = {"no name": cmd("rename_course", course=C, name=" "), "a name that is taken": cmd("rename_course", course=C, name="קורס ג"),
       "no such course": cmd("rename_course", course="אין כזה", name="אחר"), "'no course'": cmd("rename_course", course=L.NO_COURSE, name="אחר")}
check("refused with a reason: no name, a name that is taken, a course that does not exist, 'no course'", all(x["ok"] is False and x.get("error") for x in got.values())
      and "כבר יש" in got["a name that is taken"]["error"], got)
check("...and the courses are as they were", os.path.isfile(L.lecture_txt(loose)) and os.path.isfile(os.path.join(L.course_dir(C), "שלוש", "שלוש.txt")) and os.path.isfile(os.path.join(new, "שם חדש", "שם חדש.txt")))
check("...the same name again is not an error", cmd("rename_course", course=C, name=C) == {"ok": True, "name": C})
L.create_course("Math")
r = cmd("rename_course", course="Math", name="MATH")
check("only small and capital letters change: the course is renamed", r["ok"] and "MATH" in os.listdir(L.LIB_DIR) and "Math" not in os.listdir(L.LIB_DIR), (r, os.listdir(L.LIB_DIR)))
real_replace = os.replace


def held(a, b):
    if os.path.normcase(str(a)) == os.path.normcase(L.course_dir(C)):
        raise PermissionError(13, "held")
    return real_replace(a, b)


os.replace = held
try:
    r = cmd("rename_course", course=C, name="קורס ד")
finally:
    os.replace = real_replace
check("a file of the course is open in another program: it says so, and the course stays under its name", r["ok"] is False and "פתוח" in r["error"]
      and os.path.isfile(os.path.join(L.course_dir(C), "שלוש", "שלוש.txt")) and L.load_settings().get("course") == C, r)

# ...and sound kept from its lectures, not transcribed yet, follows them (26.12.2026: it was deleted, and the end of the lecture was lost)
L.kick_catchup = lambda: None
loud = (np.sin(np.arange(3 * L.TARGET_SR) / 5) * 0.3).astype(np.float32)
kept = {}
for n, c in enumerate(("Physics", "Physics 2")):   # (the second one is not renamed: only its name begins the same)
    kept[c] = lecture(c, "הרצאה")
    k = L.KeptAudio(L.lecture_txt(kept[c]), "he", c, 1000.0 + n)
    assert k.save(loud, 1010.0 + n)
    k.finish(L.lecture_txt(kept[c]))
r = [cmd("rename_course", course="Physics", name="PHYSICS"), cmd("rename_course", course="PHYSICS", name="פיזיקה")]
now_in = os.path.join(L.course_dir("פיזיקה"), "הרצאה")
jobs = L.kept_jobs()
check("rename a course: sound kept from its lecture belongs to the lecture at the new place, and to the new course", [x["ok"] for x in r] == [True, True]
      and [(j["transcript"], j["course"]) for _d, j, _w in jobs] == [(L.lecture_txt(now_in), "פיזיקה"), (L.lecture_txt(kept["Physics 2"]), "Physics 2")], (r, jobs))
real_tr, L.transcribe = L.transcribe, lambda *a, **k: "סוף ההרצאה"
try:
    the_app, rev = L.APP, L.APP.lib_rev
    done = [L.catchup_one(*jobs[0], model=object())]
    rev = L.APP.lib_rev - rev
    del L.APP   # (the second one with no App)
    done.append(L.catchup_one(*jobs[1], model=object()))
finally:
    L.transcribe, L.APP = real_tr, the_app
check("...and the page is told that the library changed (31.12.2026: also when there is no page to tell, it is transcribed)", rev == 1 and len(done) == 2, (rev, done))
check("...and it is transcribed into it, not deleted", done == ["done", "done"] and "סוף ההרצאה" in read(L.lecture_txt(now_in))
      and "סוף ההרצאה" in read(L.lecture_txt(kept["Physics 2"])) and L.kept_jobs() == [], (done, read(L.lecture_txt(now_in))))
del bin_[:]
r = [cmd("delete_course", course=c)["ok"] for c in ("", None, L.NO_COURSE, "אין כזה", "..")]
check("'no course', no name or a course that does not exist: nothing is deleted", r == [False] * 5 and bin_ == [] and os.path.isfile(L.lecture_txt(loose)), (r, bin_))
r = cmd("delete_course", course=C)
check("delete a course: that one goes to the Recycle Bin, and only it", r["ok"] and bin_ == [L.course_dir(C)] and os.path.isdir(new), (r, bin_))
check("...and the next lecture is not put in a course that is gone", L.load_settings().get("course") == L.NO_COURSE, L.load_settings().get("course"))
L.to_recycle_bin = real_bin

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
