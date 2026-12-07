"""The marks (★), without a Windows computer (29.11.2026): what App.mark_moment does for a live lecture,
a YouTube lecture and a recording (and what it refuses), the line a YouTube mark writes, how a mark is counted and read back by the library,
the course page and the lecture page, that a new mark shows at once, that Ctrl+Alt+M's action runs on its own thread and counts, and
that every mark opens MARK_LEAD_S (8) seconds before it. Not covered here (Windows only): the key press itself (RegisterHotKey), the
beep, and the "★ סומן" message drawn above the round button.   python tools/test_marks.py"""
import os
import re
import sys
import threading
import time
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagekit  # noqa: E402

L = pagekit.boot()
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:300]))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


L.APP = getattr(L, "APP", None) or L.App()
APP = L.APP
sys.modules["winsound"] = types.SimpleNamespace(Beep=lambda *a: None)   # (a test makes no sound)


def with_session(kind="live", ready=True, done=False, rec=None, fn=True):
    calls = []
    s = types.SimpleNamespace(kind=kind, ready=ready, done=done, transcript=None, stop=threading.Event(), early_marks=[])
    if fn:
        s.mark_fn = lambda k: calls.append(k)
    with APP.lock:
        APP.session, APP.rec = s, rec
    return s, calls


def n():
    return APP.mark_n


# 1. mark_moment, a live or YouTube lecture (both have a mark_fn)
with APP.lock:
    APP.session, APP.rec = None, None
n0 = n()
r = APP.mark_moment("important")
check("nothing running: refused with words, and not counted", r.get("ok") is False and r.get("error") and n() == n0, r)
s, calls = with_session()
r = APP.mark_moment("important")
check("a live lecture: the mark is made and counted (the small window shows '★ סומן' when the count changes)", r == {"ok": True, "kind": "חשוב"} and calls == ["חשוב"] and n() == n0 + 1, (r, calls, n() - n0))
for kind in ("lost", "לא הבנתי", "", None):
    s, calls = with_session()
    r = APP.mark_moment(kind)
    check(f"an older page that sends {kind!r}: it is a ★ ('חשוב') all the same", r.get("kind") == "חשוב" and calls == ["חשוב"], (r, calls))
s, calls = with_session(ready=False)
n1 = n()
t0 = L.time.time()
r = APP.mark_moment("important")
# 7.12.2026: a ★ pressed in the first ~25 s (the model loads) was refused and lost; it is kept with its time, written when the transcript starts
check("a lecture that is not ready yet (the model is loading): the ★ is kept with its time and counted, nothing written yet",
      r.get("ok") is True and r.get("held") and calls == [] and len(s.early_marks) == 1 and abs(s.early_marks[0] - t0) < 2 and n() == n1 + 1, (r, calls, s.early_marks))
s.stop.set()
r = APP.mark_moment("important")
check("...but not once the student pressed stop", r.get("ok") is False and len(s.early_marks) == 1, (r, s.early_marks))
s, calls = with_session(kind="rec", ready=False, fn=False)
r = APP.mark_moment("important")
check("a recording that is not open yet is not held like a live lecture", r.get("ok") is False and s.early_marks == [], r)
n1 = n()
s, calls = with_session(done=True)
r = APP.mark_moment("important")
check("a lecture that is over: refused, nothing written, not counted", r.get("ok") is False and calls == [] and n() == n1, (r, calls))
s, calls = with_session(kind="live", fn=False)
r = APP.mark_moment("important")
check("a session with no way to mark (not a lecture): refused", r.get("ok") is False and n() == n1, r)

# 2. a recording: the place the player reported
lec = os.path.join(L.LIB_DIR, "מבוא למדעי המחשב", "2026-11-10 10-00 הרצאה")


class Rec:
    def __init__(self, d, pos):
        self.dir, self.pos, self.lock, self.marks = d, pos, threading.Lock(), None


before_marks = L.read_marks(lec)
view0 = L.transcript_view("מבוא למדעי המחשב/2026-11-10 10-00 הרצאה")
check("the lecture starts with no marks", before_marks == [] and not [x for x in view0["lines"] if x.get("note")])
rec = Rec(lec, None)
with_session(kind="rec", fn=False, rec=rec)
r = APP.mark_moment("important")
check("a recording that has not been played yet (no place): refused, not counted", r.get("ok") is False and n() == n1 and L.read_marks(lec) == [], r)
rec.pos = 61.26
r = APP.mark_moment("important")
check("a recording: a mark at the place of the player, as a ★, and counted", r.get("ok") and L.read_marks(lec) == [{"t": 61.3, "kind": "חשוב"}] and n() == n1 + 1, (r, L.read_marks(lec)))
view1 = L.transcript_view("מבוא למדעי המחשב/2026-11-10 10-00 הרצאה")
notes = [x["note"] for x in view1["lines"] if x.get("note")]
check("the lecture page shows the new mark at once (the saved view is not kept from before)", notes == ["סימון: חשוב"], notes)
at = [x for x in view1["lines"] if x.get("note")][0]
check("...at the place that was marked, in the order of the lecture", at["t"] == 61.3 and view1["lines"] == sorted(view1["lines"], key=lambda x: x["t"]), at)
e = [x for x in L.library() if x["f"].endswith("2026-11-10 10-00 הרצאה")][0]
check("the library counts a recording's marks", e["marks"] == 1, e["marks"])
with_session(kind="rec", fn=False, rec=rec)
rev0 = APP.lib_rev
rec.pos = 90
APP.mark_moment("important")
check("a second mark is added after the first, and the library is refreshed", [m["t"] for m in L.read_marks(lec)] == [61.3, 90.0] and APP.lib_rev > rev0, (L.read_marks(lec), APP.lib_rev, rev0))

# 3. the line of a YouTube mark, and how marks of every kind are counted and read
check("a YouTube mark: the second of the video (rounded down), a line in the file's own format, and its text",
      L.yt_mark(76.8, "חשוב") == (76, "[00:01:16] [סימון: חשוב]", "[סימון: חשוב]"))
for bad in (None, -5, "", 0, float("nan")):
    check(f"a YouTube mark with the time {bad!r}: the start of the video, not an error", L.yt_mark(bad, "חשוב")[0] == 0, L.yt_mark(bad, "חשוב"))
check("an hour and more is written as hours", L.yt_mark(3725, "חשוב")[1] == "[01:02:05] [סימון: חשוב]", L.yt_mark(3725, "חשוב"))
for bad in (float("inf"), float("-inf"), "abc", "nan", [], {}):
    try:
        got = L.yt_mark(bad, "חשוב")
    except Exception as ex:   # (it used to raise OverflowError for infinity)
        got = type(ex).__name__
    check(f"a YouTube mark with the time {bad!r}: the start of the video, never an error", got == (0, "[00:00:00] [סימון: חשוב]", "[סימון: חשוב]"), got)
check("a time given as text still works", L.yt_mark("76.8", "חשוב")[0] == 76, L.yt_mark("76.8", "חשוב"))

d = os.path.join(L.LIB_DIR, "חדוא 1", "2026-11-11 12-00 הרצאה")
with open(os.path.join(d, "2026-11-11 12-00 הרצאה.txt"), "a", encoding="utf-8") as f:
    f.write(L.yt_mark(130.4, "חשוב")[1] + "\n" + "[10:05:00 | +0:05:00] [סימון: חשוב]\n" + "[10:06:00 | +0:06:00] שורה אחרי\n")
e = [x for x in L.library() if x["f"].endswith("2026-11-11 12-00 הרצאה") and x["course"] == "חדוא 1"][0]
check("the library counts marks of both formats (a live line and a YouTube line)", e["marks"] == 2, e["marks"])
marks = [m for m in L.course_marks("חדוא 1") if m["f"].endswith("2026-11-11 12-00 הרצאה")]
check("the course page lists both, each with what was said just before it",
      len(marks) == 2 and all(m["kind"] == "חשוב" and m["said"] for m in marks), marks)
check("...and the YouTube one is at the video's own time", any(m["t"] == 130 for m in marks), [m["t"] for m in marks])
check("a lecture of the made-up library that has two marks is counted as two", [x for x in L.library() if x["f"] == pagekit.NEWEST][0]["marks"] == 2)

# 4. Ctrl+Alt+M: the action runs on its own thread (it must not stop the listening), counts, and does not die without a lecture
with APP.lock:
    APP.session, APP.rec = None, None
hk = L.PauseHotkey()
s, calls = with_session()
n2 = n()
t0 = time.time()
hk.mark()
took = time.time() - t0
for _ in range(100):
    if calls:
        break
    time.sleep(0.05)
check("the shortcut's action marks the moment, as a ★, and counts it", calls == ["חשוב"] and n() == n2 + 1, (calls, n() - n2))
check("...and mark() comes back at once (the work is on another thread)", took < 0.5, took)
with APP.lock:
    APP.session, APP.rec = None, None
hk.mark()
time.sleep(0.4)
check("the shortcut with no lecture running: nothing counted, and no error", n() == n2 + 1)
src = open(os.path.join(pagekit.PROGRAM, "live_transcribe.py"), encoding="utf-8").read()
check("the shortcut is Ctrl+Alt+M (registered with Alt, Ctrl and no repeat, on the key M)",
      L.MARK_HOTKEY == "Ctrl+Alt+M" and "mods = 0x0001 | 0x0002 | 0x4000" in src and "RegisterHotKey(None, 0x4857, mods, 0x4D)" in src, L.MARK_HOTKEY)

# 5. a mark opens MARK_LEAD_S seconds before it
app = open(os.path.join(pagekit.PROGRAM, "app.html"), encoding="utf-8").read()
check("a mark opens 8 seconds before it", re.search(r"^const MARK_LEAD_S = 8;", app, re.M) is not None)
opens = re.findall(r'"&at=" \+ Math\.max\(0, [^;]*?MARK_LEAD_S\)', app)
check("every place that opens a mark goes through that number (the course page, the marks list)", len(opens) >= 2, len(opens))   # (the "lecture saved" home that opened marks too was removed on 30.11.2026)
check("no place opens a mark at its own time (a mark's time minus a number written in place)",
      not re.search(r"(?:m|first|x)\.t\s*-\s*\d+\)", app), re.findall(r".{30}(?:m|first|x)\.t\s*-\s*\d+\).{10}", app)[:3])

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
