"""Stopping a live lecture right after starting it (System/Program/live_transcribe.py). The bug of 15.10.2026: a
lecture stopped while Hevanti was still loading stayed on "stopping..." and could not be stopped. Any OS:
  python3 tools/test_stop.py"""
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["BZM_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


# the model takes long to load (the first time it is downloaded)
loading = threading.Event()


def slow_model(lang, stub_av=False):
    loading.set()
    time.sleep(3)
    return object(), 1, "test CPU"


L.get_model = slow_model
L._ensure_packages = lambda *a, **k: None
L.SCREEN_ENABLED = False
app = L.APP if getattr(L, "APP", None) is not None else L.App()
L.APP = app
C = "פיזיקה 2"
L.create_course(C)
s = app.start("live", "he", L.run_live, "he", C, course=C)
loading.wait(10)
t = time.time()
app.command({"action": "stop", "discard": True})
check("stop while loading: done at once", s.done and time.time() - t < 1, (s.done, time.time() - t))
check("stop while loading: the page is told", app.state()["session"]["done"])
s.thread.join(10)
lectures = [n for n in os.listdir(L.course_dir(C)) if os.path.isdir(os.path.join(L.course_dir(C), n))]
check("stop while loading: no lecture folder", lectures == [], lectures)
check("a new lecture can start right after", app.start("live", "he", lambda sess, *a: None, course=C) is not None)

# the live view must not show the lecture that just ended while the next one is still loading
app.live = L.LiveNow("a/old.txt", __import__("datetime").datetime.now(), course=C)
app.live.ended = True
check("live view shows the old lecture before a new one starts", L.live_state(0).get("ended") is True)
app.start("live", "he", lambda sess, *a: None, course=C)
check("a new lecture clears the old live view at once", L.live_state(0) == {"none": True}, L.live_state(0))

# a quiet live lecture keeps now_watching.txt fresh (the AI treats a file that stopped updating as a stopped lecture)
import datetime  # noqa: E402
L.LiveNow.EVERY_S, L.LiveNow.BEAT_S = 0.2, 1
ln = L.LiveNow("a/b.txt", datetime.datetime.now(), course="x")
ln.start()
time.sleep(0.6)
m1 = os.path.getmtime(L.NOW_FILE)
time.sleep(2.2)
check("live now file: rewritten while nobody speaks", os.path.getmtime(L.NOW_FILE) > m1)
ln.stop_evt.set()

# the black window's "עצירה: ... (N שניות מתחילת הסיום)" counts from the stop press, not from after the last seconds (always 0, 6.12.2026)
check("stop clock: from the stop press", L.stop_clock_start(100.0, 104.0) == 100.0, L.stop_clock_start(100.0, 104.0))
check("stop clock: now when the press is unknown", L.stop_clock_start(None, 104.0) == 104.0)
check("stop clock: never in the future", L.stop_clock_start(110.0, 104.0) == 104.0)
st = app.start("live", "he", lambda sess, *a: time.sleep(0.5), course=C)
st.ready = True
t = time.time()
app.stop_session()
check("stop clock: stop_session keeps the press time", st.stop_at is not None and abs(st.stop_at - t) < 1, st.stop_at)
st.thread.join(5)

# Hevanti closes while a live lecture is only QUICK_STOP_S seconds old: it is not saved (short_on_quit; the full run is in test_live_loop)
q = L.Session("live", "he")
check("quit: a lecture still loading is not decided here", not L.short_on_quit(q))
q.ready, q.ready_at = True, 1000.0
check("quit: 3 seconds old is deleted", L.short_on_quit(q, 1003.0))
check("quit: QUICK_STOP_S old is deleted (the same edge as the stop question)", L.short_on_quit(q, 1000.0 + L.QUICK_STOP_S))
check("quit: older than QUICK_STOP_S is saved", not L.short_on_quit(q, 1001.0 + L.QUICK_STOP_S))
q.stop.set()
check("quit: a stop the student already chose is kept", not L.short_on_quit(q, 1003.0))
r = L.Session("rec", "he")
r.ready, r.ready_at = True, 1000.0
check("quit: a recording is never deleted", not L.short_on_quit(r, 1003.0))
check("quit: no session", not L.short_on_quit(None))
kept = app.start("live", "he", lambda sess, *a: sess.stop.wait(5), course=C)
kept.ready, kept.ready_at = True, time.time()
app.command({"action": "stop", "discard": True})
app.stop_session(wait=5, quitting=True)
check("quit after the student chose 'stop and delete': still deleted (the quit does not undo it)", kept.discard)

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
