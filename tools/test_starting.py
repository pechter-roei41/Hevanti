"""Starting a lecture, a YouTube video or a recording (System/Program/live_transcribe.py, App.command): what starts, with which language and
course, what is refused and why, the course that is remembered, the offer of a recording, and the button that downloads the model.
Nothing is transcribed, downloaded or opened: the lecture itself (run_live, run_recording) and the download are stand-ins. The lecture
is in test_live_loop, the download in test_model_download. Any OS, a few seconds:
  python3 tools/test_starting.py"""
import builtins
import json
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), BZM_NO_BROWSER="1")
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []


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


app, ran = L.APP, []   # ran: what started, as (which, session, its arguments)
together = []          # lectures that were not over yet when another one started (never any)
hold = {"last": None}  # an Event: a lecture that was stopped goes on "writing the last seconds" until it is set


def stand_in(which):
    def run(sess, *args):
        together.extend(x[1] for x in ran if not x[1].done)
        last = hold["last"]
        sess.ready = True
        ran.append((which, sess, args))   # (last: the test goes on once it sees it)
        sess.stop.wait(30)
        if last is not None:
            last.wait(30)
    return run


L.run_live, L.run_recording = stand_in("live"), stand_in("rec")
L.model_check_async = lambda *a, **k: None
L.log = lambda msg: None


def models(he="ready", en="ready"):
    for lang, state in (("he", he), ("en", en)):
        L.MODEL_DL[lang].update(state=state, error="", last="", cancel=None)


def cmd(action, **kw):
    return app.command(dict(kw, action=action))


def started(action, **kw):
    """The command, and what it started: (answer, (which, session, arguments) or None)."""
    n = len(ran)
    r = cmd(action, **kw)
    if r.get("ok"):
        until(lambda: len(ran) > n)
    return r, (ran[n] if len(ran) > n else None)


def end():
    """The session that runs is stopped, and over."""
    s = app.session
    if s is not None and not s.done:
        cmd("stop")
        s.thread.join(20)


def saved_course():
    return L.load_settings().get("course")


def lecture(course, name, first="# תמלול", state=None, state_name=L.STATE_NAME):
    d = os.path.join(L.course_dir(course), name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name + ".txt"), "w", encoding="utf-8") as f:
        f.write(first + "\n")
    if state is not None:
        with open(os.path.join(d, state_name), "w", encoding="utf-8") as f:
            f.write(state if isinstance(state, str) else json.dumps(state))
    return f"{course}/{name}"


models()
# ------------------------------------------------------------------------------- 1. a live lecture
hold["last"] = threading.Event()   # (the first one takes a moment to end)
r, (which, s, args) = started("start_live", lang="he", course="פיזיקה")
check("a live lecture starts, in its language and course", r == {"ok": True} and which == "live" and s.kind == "live" and s.lang == "he" and s.course == "פיזיקה" and args == ("he", "פיזיקה"), (r, s.info(), args))
check("...it is not a YouTube video", s.yt is None and s.info()["yt"] is None, s.yt)
check("...and its course is chosen the next time", saved_course() == "פיזיקה" and app.state()["course"] == "פיזיקה", saved_course())
threading.Timer(0.4, hold["last"].set).start()
hold["last"] = None
r, (which, s2, args) = started("start_live", lang="en", course="")
check("another one starts while the first runs: the first is stopped and over before", s.stop.is_set() and s.done and not together and app.session is s2 and not s2.done, (s.info(), s2.info(), len(together)))
check("an English lecture with no course", s2.lang == "en" and args == ("en", L.NO_COURSE) and s2.course == L.NO_COURSE and saved_course() == L.NO_COURSE, (args, saved_course()))
end()

# ------------------------------------------------------------------------------- 2. the lecture before is still being finished
VIDEO = "https://www.youtube.com/watch?v=F1_uOZeYLVE"
film = os.path.join(TMP, "הרצאה 3.mp4")
open(film, "wb").close()
in_library = lecture("כימיה", "הרצאה 3", state={"path": film, "lang": "en", "title": "שיעור שלישי"})
hold["last"] = threading.Event()
r, (which, s, args) = started("start_live", lang="he", course="פיזיקה")
cmd("stop")
n, said = len(ran), []
for a, kw in (("start_live", {}), ("start_youtube", {"url": VIDEO}), ("start_recording", {"source": film}), ("open_recording", {"f": in_library})):
    r = cmd(a, lang="he", course="אחר", **kw)
    said.append(r.get("ok") is False and r.get("stopping") is True and "עוד מסיים" in r.get("error", ""))
check("the last seconds are still being written: nothing new starts, and the student is told why", said == [True] * 4 and len(ran) == n and app.session is s and not s.done, (said, len(ran) - n))
check("...the page shows that it is stopping", app.state()["session"]["stopping"] is True, app.state()["session"])
check("...and the course that was asked for is not remembered", saved_course() == "פיזיקה", saved_course())
hold["last"].set()
s.thread.join(10)
hold["last"] = None
r, got = started("start_live", lang="he", course="אחר")
check("once it is over a new one starts", r == {"ok": True} and got and got[1] is app.session and s.done, r)
end()

# ------------------------------------------------------------------------------- 3. a YouTube video
r, (which, s, args) = started("start_youtube", url=VIDEO, lang="en", course="ביולוגיה")
check("a YouTube video starts as a live lecture, with its video", r == {"ok": True, "youtube": True} and which == "live" and args == ("en", "ביולוגיה") and s.course == "ביולוגיה"
      and s.yt == {"id": "F1_uOZeYLVE", "url": VIDEO, "start": 0} and saved_course() == "ביולוגיה", (r, s.yt, args))
end()
got = {}
for url in ("youtu.be/F1_uOZeYLVE?t=1m30s", "https://www.youtube.com/live/F1_uOZeYLVE?start=90", "https://m.youtube.com/watch?v=F1_uOZeYLVE&t=90"):
    r, x = started("start_youtube", url=url, lang="he", course="ביולוגיה")
    got[url] = x and x[1].yt
    end()
check("a link to a moment in the video starts there, whatever the link looks like", all(y == {"id": "F1_uOZeYLVE", "url": VIDEO, "start": 90} for y in got.values()), got)
r, x = started("start_recording", source=VIDEO, title="שם", lang="he", course="ביולוגיה")
check("a YouTube link given as a recording is played in the player, never downloaded", r == {"ok": True, "youtube": True} and x[0] == "live" and x[1].yt["id"] == "F1_uOZeYLVE", (r, x))
end()
lecture("ביולוגיה", "2026-12-01 10-00 יוטיוב", f"# תמלול סרטון יוטיוב (עברית) - {VIDEO} | מזהה: F1_uOZeYLVE | התחלה 2026-12-01 10:00\n[0:00:05] שלום",
        {"pos": 754.6, "covered": [[0, 750]]}, L.YT_STATE)
where = []
for course, url in (("ביולוגיה", VIDEO), ("ביולוגיה", VIDEO + "&t=20"), ("פיזיקה", VIDEO), ("ביולוגיה", VIDEO.replace("F1_", "F2_"))):
    r, x = started("start_youtube", url=url, lang="he", course=course)
    where.append(x and x[1].yt["start"])
    end()
check("a video watched before goes on from its place; a moment in the link, another course or another video does not", where == [754, 20, 0, 0], where)
cmd("set_course", course="פיזיקה")
n = len(ran)
bad = [cmd("start_youtube", url=u, lang="he", course="ביולוגיה") for u in ("", None, "https://example.com/watch?v=F1_uOZeYLVE", "https://www.youtube.com/", "https://youtu.be/short")]
check("what is not a video's link starts nothing, says so, and does not change the course", all(b.get("ok") is False and "יוטיוב" in b.get("error", "") for b in bad) and len(ran) == n
      and saved_course() == "פיזיקה", (bad, saved_course()))

# ------------------------------------------------------------------------------- 4. a recording
bad = [cmd("start_recording", source=x, lang="he", course="כימיה") for x in ("", "   ", None)]
check("no recording was chosen: nothing starts, and it says so", all(b.get("ok") is False and "הקלטה" in b.get("error", "") for b in bad) and len(ran) == n and saved_course() == "פיזיקה", bad)
r, (which, s, args) = started("start_recording", source=f"  {film} ", lang="en", course="כימיה")
check("a recording starts, named after its file", r == {"ok": True} and which == "rec" and s.kind == "rec" and s.lang == "en" and args == (film, "en", "כימיה") and s.title == "הרצאה 3"
      and s.course == "כימיה" and saved_course() == "כימיה", (r, s.info(), args))
end()
LINK = "https://example.com/Panopto/abc.mp4"
r, (which, s, args) = started("start_recording", source=LINK, title="מבוא לכימיה", lang="he", course="כימיה")
check("a recording from a link gets the name the page knows", s.title == "מבוא לכימיה" and L.LINK_TITLES.get(LINK) == "מבוא לכימיה" and args[0] == LINK, (s.title, L.LINK_TITLES))
end()

# ------------------------------------------------------------------------------- 5. a recording that is in the library
r, (which, s, args) = started("open_recording", f=in_library, lang="he", course="אחר")
media = args[0]
check("a recording from the library opens in its own language, course and name", r == {"ok": True} and which == "rec" and args[1:] == ("en", "כימיה") and s.lang == "en" and s.course == "כימיה"
      and s.title == media.title == "שיעור שלישי" and media.path == media.video == media.audio == film, (r, s.info(), vars(media)))
end()
cmd("set_course", course="פיזיקה")
models("missing", "missing")
r, x = started("open_recording", f=in_library)
check("...also with no transcription model on the computer, and the chosen course stays", r == {"ok": True} and x and saved_course() == "פיזיקה", (r, saved_course()))
end()
models()
sound = os.path.join(TMP, "קול.m4a")
open(sound, "wb").close()
f = lecture("כימיה", "קול ותמונה", state={"path": film, "audio": sound, "video": os.path.join(TMP, "נמחק.mp4")})
r, (which, s, args) = started("open_recording", f=f)
check("sound in a file of its own, and a picture file that is gone: it opens with no slides, in Hebrew when nothing is written", args[0].audio == sound and args[0].video is None and args[0].path == film
      and args[1] == "he" and s.title == "הרצאה 3", vars(args[0]))
end()
held = {"left": 0, "tries": 0, "name": L.STATE_NAME}


def held_open(path, *a, **k):   # another program (OneDrive, an antivirus) holds the recording's progress file
    if str(path).endswith(held["name"]) and held["left"] > 0:
        held["left"] -= 1
        held["tries"] += 1
        raise PermissionError(13, "held", path)
    return builtins.open(path, *a, **k)


L.open = held_open
held["left"] = 2
r, x = started("open_recording", f=in_library)
check("its progress file is held for a moment: it opens all the same", r == {"ok": True} and x and x[2][0].path == film and x[2][1] == "en" and held["tries"] == 2, (r, held))
end()
held["left"] = 10 ** 6
n, t = len(ran), time.time()
r = cmd("open_recording", f=in_library)
check("...held for longer: nothing starts, the page is answered within a few seconds, and nothing is deleted", r == {"ok": False, "view": in_library} and len(ran) == n and time.time() - t < 5 and os.path.isfile(film)
      and os.path.isfile(os.path.join(L.course_dir("כימיה"), "הרצאה 3", L.STATE_NAME)), (r, time.time() - t))
held["left"] = 0

# the list of lectures remembers what it read: a file that was held at that moment must not be remembered as "no recording" or "empty"
listed = lecture("כימיה", "ברשימה", "# תמלול הקלטה (עברית) - ברשימה | אורך: 1:00:00 | גרסה: 2.34\n[0:00:05] שלום", {"path": film})


def in_list():
    e = next(e for e in L.library() if e["f"] == listed)
    return e["kind"], e["lines"], e["has_media"]


for what, name in (("progress file", L.STATE_NAME), ("transcript", "ברשימה.txt")):
    L._LIB_CACHE.clear()
    held.update(left=10 ** 6, name=name)
    t = time.time()
    first, took = in_list(), time.time() - t
    held["left"] = 0
    check(f"the list, while a recording's {what} is held: it does not wait, and the recording can be played again the next time the list is read", took < 1 and first != ("rec", 1, True) and in_list() == ("rec", 1, True), (took, first, in_list()))
opened, L.open = [], lambda path, *a, **k: (opened.append(path), builtins.open(path, *a, **k))[1]
in_list()
check("...and what was read whole is remembered, not read again", opened == [], opened)
del L.open
n = len(ran)
gone = [lecture("כימיה", "הקובץ נמחק", state={"path": os.path.join(TMP, "אין.mp4")}), lecture("כימיה", "לא הקלטה"), lecture("כימיה", "קובץ פגום", state="{"), "כימיה/אין כזאת", "../x", ""]
rs = [cmd("open_recording", f=f) for f in gone]
check("the recording is no longer on the computer: nothing starts, and the page is told to show the lecture's text", rs == [{"ok": False, "view": f} for f in gone] and len(ran) == n, rs)

# a damaged progress file that is still JSON, but not what Hevanti writes: until 27.12.2026 one such file emptied the whole list of lectures
n, answers = len(ran), []
for i, broken in enumerate(("[]", "null", "5", '"x"', '{"path": 7}', '{"path": ["a"], "audio": {}}', '{"path": null, "audio": 3, "lang": 4}')):
    f = lecture("כימיה", f"משובש {i}", f"# תמלול הקלטה (עברית) - משובש {i} | אורך: 1:00:00 | גרסה: 2.34\n[0:00:05] שלום", state=broken)
    try:
        listed_now = {e["f"]: e["has_media"] for e in L.library()}
        answers.append((cmd("open_recording", f=f) == {"ok": False, "view": f}, listed_now.get(f), listed_now.get(listed)))
    except Exception as ex:
        answers.append(repr(ex))
check("a damaged progress file: that lecture shows its text, and the other lectures are listed as always", answers == [(True, False, True)] * 7 and len(ran) == n, answers)
f = lecture("כימיה", "שדות משובשים", state={"path": film, "video": 5, "audio": [1], "title": 6, "lang": 7})
try:
    r, x = started("open_recording", f=f)
    got = (r, x and (x[2][0].path, x[2][0].audio, x[2][0].video, x[2][1]))
except Exception as ex:
    got = repr(ex)
check("...and when only some of it is damaged, the recording opens with the rest", got == ({"ok": True}, (film, film, film, "he")), got)   # (no picture file is named: the pictures of the recording itself)
end()
r, x = started("open_recording", f=lecture("כימיה", "קול בלבד", state={"path": film, "video": None}))
check("...one that was kept as sound only opens without a picture", x and x[2][0].video is None, x and vars(x[2][0]))
end()
n = len(ran)

answers = []
for broken in ("[]", "null", "5"):
    rec = L.Recording.__new__(L.Recording)
    rec.out_path, rec.cache_path, rec.duration, rec.lock = os.path.join(TMP, "אין.txt"), os.path.join(TMP, "state.json"), 60.0, threading.RLock()
    with open(rec.cache_path, "w", encoding="utf-8") as h:
        h.write(broken)
    try:
        answers.append(rec.restore())
    except Exception as ex:
        answers.append(repr(ex))
check("...and a recording whose progress is damaged is transcribed from its beginning", answers == [None] * 3, answers)

# a link that is not an address at all
broken_links = ("https://[x", "https://[youtube.com/watch?v=F1_uOZeYLVE", "http://a]b/c.mp4")
answers = []
for u in broken_links:
    try:
        answers.append(cmd("start_youtube", url=u, lang="he", course="ביולוגיה"))
    except Exception as ex:
        answers.append(repr(ex))
check("a broken link instead of a video: the usual words, and nothing starts", all(isinstance(r, dict) and r.get("ok") is False and "ביוטיוב" in r.get("error", "") for r in answers), answers)
told, asked_net, real_problem, real_http, answers = [], [], L.problem, L._http, []
L.problem = lambda m, *a, **k: told.append(m)
L._http = lambda *a, **k: asked_net.append(a)
try:
    for u in broken_links:
        try:
            answers.append(L._fetch_link(u))
        except Exception as ex:
            answers.append(repr(ex))
finally:
    L.problem, L._http = real_problem, real_http
check("...and instead of a recording: it says that the link could not be downloaded", answers == [None] * 3 and len(told) == 3 and not asked_net and all("בדקו את הקישור" in m for m in told), (answers, told, asked_net))

# ------------------------------------------------------------------------------- 6. a recording that is offered (dragged onto Hevanti, or from a link)
cmd("offer", source=film)
p = app.state()["pending"]
check("an offered recording is shown with its name, and nothing starts", p == {"source": film, "name": "הרצאה 3", "title": "", "via": ""} and len(ran) == n, p)
cmd("dismiss_pending")
check("the student said no: the offer is gone, and nothing started", app.state()["pending"] is None and len(ran) == n, app.state()["pending"])
cmd("offer", source=LINK, name="מבוא", via="link")
p = app.state()["pending"]
r, x = started("start_recording", source=LINK, title=p["title"], lang="he", course="כימיה")
check("the student said yes: the recording starts, and the offer is gone", p["name"] == p["title"] == "מבוא" and p["via"] == "link" and x[1].title == "מבוא" and app.state()["pending"] is None, (p, app.state()["pending"]))
end()

# ------------------------------------------------------------------------------- 7. courses
cmd("set_course", course="פיזיקה")
check("the course the student chose is remembered", saved_course() == "פיזיקה", saved_course())
cmd("set_course", course="")
check("...also 'no course'", saved_course() == L.NO_COURSE, saved_course())
rev = app.state()["lib_rev"]
r = cmd("new_course", name="Algebra", terms=["מטריצה", "וקטור", 7])
check("a new course is made, with its words, and it is the chosen one", r == {"ok": True, "course": "Algebra", "existed": False, "renamed": False} and saved_course() == "Algebra"
      and os.path.isdir(L.course_dir("Algebra")) and L.read_glossary("Algebra") == ["מטריצה", "וקטור"] and app.state()["lib_rev"] > rev, (r, saved_course(), L.read_glossary("Algebra")))
cmd("set_course", course="פיזיקה")
r = cmd("new_course", name="algebra" if os.name == "nt" else "Algebra", terms=["אחר"])   # (Windows: the same folder, whatever the case)
check("a course that is there already is chosen, and its words are kept", r["ok"] and r["existed"] is True and saved_course() == r["course"] == "Algebra"
      and L.read_glossary("Algebra") == ["מטריצה", "וקטור"], (r, saved_course(), L.read_glossary("Algebra")))
cmd("set_course", course="פיזיקה")
bad = [cmd("new_course", name=x) for x in ("", "   ", None)]
check("a course with no name is not made, and the chosen one stays", all(b.get("ok") is False and "שם" in b.get("error", "") for b in bad) and saved_course() == "פיזיקה", (bad, saved_course()))

# ------------------------------------------------------------------------------- 8. the model: its download, and starting it again
downloads, on_disk, result = [], set(), {"error": None}   # downloads: [language, its cancel, may it end]


def fake_path(name, cancel=None):
    lang = "en" if name == L.model_name("en") else "he"
    go = threading.Event()
    downloads.append([lang, cancel, go])
    while not go.wait(0.01):
        if cancel.is_set() and not result.get("slow"):
            raise InterruptedError("stopped")
    if result["error"]:
        raise result["error"]
    on_disk.add(lang)
    return name


L.model_path, L.model_on_disk = fake_path, lambda lang: L.model_lang(lang) in on_disk
L.ERROR_LOG = os.path.join(TMP, "err.txt")


def state(lang="he"):
    return app.state()["models"][lang]


models("missing", "missing")
r = cmd("download_model", lang="he")
until(lambda: downloads)
check("the download of a model begins, only of the language that was asked for", r["ok"] and r["models"]["he"]["state"] == "downloading" and r["models"]["en"]["state"] == "missing" and [x[0] for x in downloads] == ["he"], (r, downloads))
cmd("download_model", lang="he")
r = cmd("start_live", lang="he", course="כימיה")
time.sleep(0.2)
check("pressed again, or 'start' pressed meanwhile: one download, no lecture, and the page is told what is missing", len(downloads) == 1 and r.get("ok") is False and r.get("model_missing") == "he"
      and saved_course() == "פיזיקה", (len(downloads), r, saved_course()))
r = cmd("restart_model", lang="he")
until(lambda: len(downloads) == 2)
check("'start again': the stuck download is stopped, and one new one begins", r["ok"] and downloads[0][1].is_set() and len(downloads) == 2 and not downloads[1][1].is_set() and state()["state"] == "downloading", (downloads, state()))
downloads[1][2].set()
check("the download is over: the model is ready, and a lecture starts", until(lambda: state()["state"] == "ready") and started("start_live", lang="he", course="כימיה")[0] == {"ok": True}, state())
end()
n = len(downloads)
r = cmd("restart_model", lang="he")
r2 = cmd("restart_model", lang="en")
time.sleep(0.2)
check("'start again' with no download running does nothing", r["ok"] and r2["ok"] and len(downloads) == n and state()["state"] == "ready" and state("en")["state"] == "missing", (len(downloads) - n, state(), state("en")))
models("missing", "missing")
r = cmd("download_model", lang="he")
check("the model is on the computer after all: it is ready, and nothing is downloaded", r["models"]["he"]["state"] == "ready" and len(downloads) == n, r)
result["error"] = RuntimeError("boom")
cmd("download_model", lang="en")
until(lambda: len(downloads) == n + 1)
downloads[-1][2].set()
check("a download that fails says so", until(lambda: state("en")["state"] == "failed") and state("en")["error"], state("en"))
result["error"] = None
cmd("download_model", lang="en")
until(lambda: len(downloads) == n + 2)
check("...and the button tries again, with the old message gone", state("en")["state"] == "downloading" and not state("en")["error"], state("en"))
result.update(slow=True)   # the old download does not stop at once, and fails after the new one began
cmd("restart_model", lang="en")
until(lambda: len(downloads) == n + 3)
result["error"] = RuntimeError("late")
downloads[n + 1][2].set()
time.sleep(0.3)
check("the stopped download's failure does not touch the new one", state("en")["state"] == "downloading" and not state("en")["error"], state("en"))
result["error"] = None
downloads[-1][2].set()
check("...which ends as usual", until(lambda: state("en")["state"] == "ready"), state("en"))

check("two never ran at the same time", not together, len(together))

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.stdout.flush()
os._exit(1 if fails else 0)
