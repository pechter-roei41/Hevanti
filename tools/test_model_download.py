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
REAL_HTTP = L._http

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
try:
    r = L.fast_download("ivrit-ai/whisper-large-v3-turbo-ct2")
except L.NetworkDown:
    r = "network down"
api_calls = [c for c in calls if "/api/models/" in c]
check("fast download: the first call is tried 4 times, then it says the line is down (no internet is not a reason for the slow way)",
      r == "network down" and len(api_calls) == 4, (r, len(api_calls)))
check("fast download: ...and it does not go the regular way for it", not any("הורדה רגילה" in x for x in lines), lines)
check("fast download: the retries are said too", any("מנסה שוב" in x for x in lines), lines)


def bad_answer(url, headers=None, timeout=30):   # the server answers, but not in a shape the fast way knows: the regular way is right
    raise ValueError("unexpected answer")


L._http = bad_answer
r = L.fast_download("ivrit-ai/whisper-large-v3-turbo-ct2")
check("fast download: an answer it cannot use (not the line) still goes the regular way", r is None and any("הורדה רגילה" in x for x in lines), lines[-2:])
L._http = failing_http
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

# --- 9: a weak or cut line, against a made-up Hugging Face on this computer (7.12.2026: 20 s without internet sent the whole
#        download the slow way from zero, and a line cut every 1 MB never finished a 16 MB piece)
import http.server  # noqa: E402
import json as _json  # noqa: E402
import socketserver  # noqa: E402

SIZE = 3 * 1024 * 1024
DATA = os.urandom(SIZE)
NET = {"down_until": 0, "reset_every": 0, "rate": 0, "ranges": True, "small_fails": 0, "served": 0}


class FakeHF(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_GET(self):
        if time.time() < NET["down_until"]:
            self.connection.close()
            return
        if "/api/models/" in self.path:
            b = _json.dumps({"sha": "abc", "siblings": [{"rfilename": "model.bin", "size": SIZE}, {"rfilename": "config.json", "size": 2}]}).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            return
        if self.path.endswith("config.json"):
            if NET["small_fails"] > 0:
                NET["small_fails"] -= 1
                self.connection.close()
                return
            self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}")
            return
        rng = self.headers.get("Range") if NET["ranges"] else None
        a, b = (int(rng[6:].split("-")[0]), int(rng.split("-")[1] or SIZE - 1)) if rng else (0, SIZE - 1)
        self.send_response(206 if rng else 200)
        self.send_header("Content-Length", str(b - a + 1))
        self.end_headers()
        pos, sent = a, 0
        while pos <= b:
            if time.time() < NET["down_until"]:
                self.connection.close()
                return
            n = min(16384, b - pos + 1)
            try:
                self.wfile.write(DATA[pos:pos + n])
            except OSError:
                return
            pos += n
            sent += n
            NET["served"] += n
            if NET["reset_every"] and sent >= NET["reset_every"]:
                self.connection.close()
                return
            if NET["rate"]:
                time.sleep(n / NET["rate"])


class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


srv = Srv(("127.0.0.1", 0), FakeHF)
threading.Thread(target=srv.serve_forever, daemon=True).start()
L._http = REAL_HTTP
L._progress_line = lambda text, end=False: lines.append(text)
L.log = lambda *a, **k: lines.append(" ".join(map(str, a)))
L.HF = f"http://127.0.0.1:{srv.server_address[1]}"
L.FAST_CHUNK, L.FAST_READ_S, L.NET_PATIENCE_S, L.FAST_LIST_WAITS = 256 * 1024, 2, 3, (0.2, 0.2, 0.2)
REPO = "test/model"
DEST = lambda: os.path.join(L.MODEL_DIR, "fast", "test__model")  # noqa: E731


def fresh(**kw):
    import shutil
    shutil.rmtree(os.path.join(L.MODEL_DIR, "fast"), ignore_errors=True)
    NET.update(down_until=0, reset_every=0, rate=0, ranges=True, small_fails=0, served=0)
    NET.update(kw)
    del lines[:]


def same(d):
    with open(os.path.join(d, "model.bin"), "rb") as f:
        return f.read() == DATA


fresh(rate=400_000)
threading.Timer(0.8, lambda: NET.update(down_until=time.time() + 2)).start()
r = L.fast_download(REPO)
check("weak line: 2 s without internet in the middle - the fast download waits and finishes, the file is whole", r and same(r), (r, lines[-3:]))
check("weak line: ...and nothing is downloaded twice", NET["served"] < SIZE * 1.15, NET["served"] / SIZE)

fresh(reset_every=100 * 1024)
r = L.fast_download(REPO)
check("cut line: cut every 100 KB (less than a piece) - each piece goes on from the byte it reached and the download finishes", r and same(r), lines[-3:])
check("cut line: ...without asking again for what already came", NET["served"] < SIZE * 1.15, NET["served"] / SIZE)

fresh(rate=300_000)
threading.Timer(1.5, lambda: NET.update(down_until=time.time() + 6)).start()
try:
    r = L.fast_download(REPO)
except L.NetworkDown:
    r = "network down"
st = {}
try:
    with open(os.path.join(DEST(), "model.bin.progress.json"), encoding="utf-8") as f:
        st = _json.load(f)
except OSError:
    pass
check("long drop: past the patience the try ends as 'the line is down' (no slow way, no failure from zero)", r == "network down", r)
check("long drop: what came down is kept, also half a piece", os.path.exists(os.path.join(DEST(), "model.bin.part")) and (st.get("done") or st.get("part")), st)
check("long drop: the page is told in words, with no percent (no internet, it goes on by itself)",
      any("אין חיבור לאינטרנט" in x and "%" not in x for x in lines), lines[-3:])
before = NET["served"]
NET.update(down_until=0, rate=0)
r = L.fast_download(REPO)
check("long drop: when the line is back the next try goes on from where it stopped, and the file is whole", r and same(r), lines[-2:])
check("long drop: ...the whole download moved the file about once", NET["served"] < SIZE * 1.2, (before / SIZE, NET["served"] / SIZE))

fresh(small_fails=2)
r = L.fast_download(REPO)
check("a small file (config.json) that fails a few times is tried again, the fast download is not thrown away", r and same(r), lines[-3:])

fresh(ranges=False)
r = L.fast_download(REPO)
check("a server that does not send pieces (no Range): the regular way, as before", r is None and any("הורדה רגילה" in x for x in lines), lines[-2:])

# model_download tries again by itself after a network failure, and says so; after the give-up time it fails with words
L._http = failing_http
tries = []


def flaky_path(name, cancel=None):
    tries.append(1)
    if len(tries) < 3:
        raise L.NetworkDown("no connection")
    return "x"


real_path, real_disk = L.model_path, L.model_on_disk
L.model_path, L.model_on_disk = flaky_path, lambda lang: True
L.NET_RETRY_S = (0.1,)
L.MODEL_DL["he"].update(state="missing", error="", last="", cancel=None)
del lines[:]
L.model_download("he")
for _ in range(50):
    if L.MODEL_DL["he"]["state"] != "downloading":
        break
    time.sleep(0.1)
check("no internet: the download tries again by itself and ends ready when the line is back", L.MODEL_DL["he"]["state"] == "ready" and len(tries) == 3,
      (L.MODEL_DL["he"]["state"], len(tries)))
check("no internet: ...and the page is told it will try again by itself, and that what came down stays",
      any("אין חיבור לאינטרנט" in x and "לבד" in x and "נשמר" in x for x in lines), lines)
L.model_path = lambda name, cancel=None: (_ for _ in ()).throw(L.NetworkDown("no connection"))
L.NET_GIVE_UP_S = 0.3
L.MODEL_DL["he"].update(state="missing", error="", last="", cancel=None)
L.model_download("he")
for _ in range(50):
    if L.MODEL_DL["he"]["state"] != "downloading":
        break
    time.sleep(0.1)
check("no internet for the whole give-up time: it fails, with words (and what came down stays)",
      L.MODEL_DL["he"]["state"] == "failed" and "אין חיבור" in L.MODEL_DL["he"]["error"] and "נשמר" in L.MODEL_DL["he"]["error"], L.MODEL_DL["he"])
L.model_path, L.model_on_disk = real_path, real_disk
L.MODEL_DL["he"].update(state="downloading", last="מוריד את מודל העברית: 41% (600/1500MB)")
m = L.model_public("אין חיבור לאינטרנט. ההורדה תמשיך לבד כשהחיבור יחזור (ירדו 600 מתוך 1500MB).")["he"]["msg"]
check("no internet: the page shows that line, not the last percent as if all were well", "אין חיבור" in m, m)
L.MODEL_DL["he"].update(state="missing", last="")
srv.shutdown()

print("all passed" if not fails else f"{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
