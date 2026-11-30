"""The model download and the stop of a live lecture: what the laptop test of 30.11.2026 found
(System/Program/live_transcribe.py). No network, no model, any OS:
  PYTHONUTF8=1 python tools/test_model_download.py"""
import os
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROG = os.path.join(HERE, "System", "Program")
os.environ["BZM_DATA_DIR"] = tempfile.mkdtemp()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, PROG)
import live_transcribe as L  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)))
    if not ok:
        fails.append(name)


# --- 3: a stop never starts a piece that cannot end in time
check("stop: a piece that fits the budget may start", L.tail_piece_fits(100, 108, 5, 0.8))
check("stop: a long piece on a slow computer is skipped, not started", not L.tail_piece_fits(100, 108, 25, 0.8))
check("stop: with no measurement a piece costs its own length", not L.tail_piece_fits(100, 108, 12, 0))
check("stop: nothing starts after the deadline", not L.tail_piece_fits(109, 108, 0.1, 0.5))
check("stop: the budget is a few seconds", L.TAIL_BUDGET_S <= 10, L.TAIL_BUDGET_S)

# --- 2: the page never goes back to "starting" while a percent is known
L.MODEL_DL["he"].update(state="downloading", error="", last="")
m = L.model_public("מוריד את מודל העברית: 41% (660/1600MB) 9.4MB/s")["he"]["msg"]
check("progress: a line with a percent is passed on", "41%" in m, m)
m = L.model_public("")["he"]["msg"]
check("progress: no line (the first second) keeps the last percent", "41%" in m, m)
m = L.model_public("מוריד את המודל בדרך הרגילה: ירדו 700MB")["he"]["msg"]
check("progress: the regular download shows its MB", "700MB" in m, m)
m = L.model_public("מוריד את ההקלטה: 90%")["he"]["msg"]
check("progress: a recording's line is not the model's", "ההקלטה" not in m, m)
L.model_set("he", "missing")
check("progress: the last percent is forgotten when the download ends", L.MODEL_DL["he"]["last"] == "")
check("progress: nothing is shown when not downloading", L.model_public("מוריד: 5%")["he"]["msg"] == "")

# --- 5: a short network failure does not send the whole download the slow way
calls = []
lines = []


def failing_http(url, headers=None, timeout=30):
    calls.append(url)
    raise OSError("getaddrinfo failed")


L._http = failing_http
L._progress_line = lambda text, end=False: lines.append(text)
L.save_error = lambda *a, **k: None
L.log = lambda *a, **k: None
L.FAST_LIST_WAITS = (0, 0, 0)
L.MODEL_DIR = tempfile.mkdtemp()
r = L.fast_download("ivrit-ai/whisper-large-v3-turbo-ct2")
api_calls = [c for c in calls if "/api/models/" in c]
check("fast download: the first call is tried 4 times before giving up", r is None and len(api_calls) == 4, (r, len(api_calls)))
check("fast download: the page is told it goes the regular way (plain Hebrew)", any("הורדה רגילה" in x and "איטית" in x for x in lines), lines)
check("fast download: the retries are said too", any("מנסה שוב" in x for x in lines), lines)
calls.clear()
cancel = threading.Event()
cancel.set()
L.FAST_LIST_WAITS = (30, 30, 30)
t = time.time()
L.fast_download("ivrit-ai/whisper-large-v3-turbo-ct2", cancel)
check("fast download: a cancelled one does not wait out its retries", time.time() - t < 5 and len(calls) == 1, (time.time() - t, len(calls)))

# --- 6: restart a download that looks stuck
started = []
done_evs = []


def fake_model_path(name, cancel=None):
    ev = threading.Event()
    started.append(cancel)
    done_evs.append(ev)
    cancel.wait(5)   # the stuck download: it ends only when it is cancelled
    raise IOError("cancelled")


L.model_path = fake_model_path
L.model_on_disk = lambda lang: False
L.MODEL_DL["he"].update(state="missing", error="", last="")
check("restart: nothing to restart when nothing downloads", L.model_restart("he") is False)
L.model_download("he")
time.sleep(0.3)
first = started[0]
check("restart: a download is running", L.MODEL_DL["he"]["state"] == "downloading" and not first.is_set())
check("restart: restarting returns True", L.model_restart("he") is True)
time.sleep(0.5)
check("restart: the old download was told to stop", first.is_set())
check("restart: a new download started, with its own stop flag", len(started) == 2 and started[1] is not first and not started[1].is_set(), len(started))
check("restart: the page still sees a download (not a failure from the old one)", L.MODEL_DL["he"]["state"] == "downloading", L.MODEL_DL["he"]["state"])
started[1].set()
time.sleep(0.5)
check("restart: a cancelled download reports nothing", L.MODEL_DL["he"]["state"] == "downloading")
L.MODEL_DL["he"].update(state="missing")

# --- 8: no percent or minutes from an estimated size (a stream in pieces)
seen = []
L._progress_line = lambda text, end=False: seen.append(text)


def fake_ytdlp(args, password, on_line):
    for got, total, est in ((100 << 20, "NA", 388 << 20), (200 << 20, "NA", 851 << 20), (300 << 20, "NA", 480 << 20)):
        on_line(f"BZM|{got}|{total}|{est}")
    on_line(f"BZM|{50 << 20}|{100 << 20}|NA")
    return False, []


L.run_ytdlp = fake_ytdlp
L._ytdlp_get("https://x/y.m3u8", "bestaudio", "t", "את ההקלטה", None)
check("download: an estimated size shows only MB, no percent and no minutes", all("%" not in x and "דקות" not in x for x in seen[:3]) and "100MB" in seen[0], seen[:3])
check("download: an exact size still shows percent", "50%" in seen[3], seen[3])

# --- 4: quit ends the process even when a download thread is stuck
code = ("import sys, threading, time\n"
        "sys.path.insert(0, %r)\n"
        "import live_transcribe as L\n"
        "t = threading.Thread(target=lambda: time.sleep(60)); t.start()\n"   # (a thread that does not end: the normal exit would wait for it)
        "L.hard_exit(0)\n" % PROG)
t0 = time.time()
env = dict(os.environ, PYTHONUTF8="1")
p = subprocess.run([sys.executable, "-c", code], env=env, timeout=40, capture_output=True)
check("quit: the process ends at once even with a stuck thread", p.returncode == 0 and time.time() - t0 < 20, (p.returncode, time.time() - t0, p.stderr[-200:]))

print("all passed" if not fails else f"{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
