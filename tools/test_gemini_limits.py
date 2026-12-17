"""The waiting times and limits of a question to Gemini (29.11.2026), with the real values of
the constants where it can be done in seconds, and with the sums that make the promise "an answer starts within 25 seconds, or it gives up":
  - the documented numbers (2 models, 8 s to find the models, 15 s to start, 25 s in all, 45 s of silence, 60 and 90 s for a whole lecture)
    and the sums between them;
  - finding the models for a live question stops after PROBE_LIVE_S (a listing that never answers);
  - the start limit of a live question is what is left of the total, never more; a whole lecture has its own, longer start limit;
  - the light model is tried once more only when the quota stopped the others, never after a busy or retired model;
  - the quota is the error the student gets when it is what stopped one of the tries.
A made-up Gemini on this computer (HEVANTI_GEMINI_URL). Any OS, about 40 seconds.   python tools/test_gemini_limits.py"""
import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp()
os.environ["BZM_DATA_DIR"] = os.path.join(tmp, "data")
os.environ["BZM_GEMINI_DIR"] = os.path.join(tmp, "gemini")
os.environ["LOCALAPPDATA"] = os.path.join(tmp, "local")
os.environ["HOME"] = os.environ["USERPROFILE"] = os.path.join(tmp, "home")
os.environ["BZM_NO_BROWSER"] = "1"

KEY = "AQ.fake-key"
MODELS = ["gemini-flash-latest", "gemini-2.5-flash", "gemini-2.5-flash-lite"]
BEHAVE = {}        # model -> "ok" | "503" | "429" | "stall"
LOG = []           # the models that got a streamed question, in order
LIST_DELAY = [0.0]  # seconds the list of models takes
PROBE_DELAY = [0.0]  # seconds a one-word probe question takes
STALL = [3.5]       # seconds a model that "thinks" takes to start


def sse(*chunks):
    return "".join("data: " + json.dumps(c, ensure_ascii=False) + "\n\n" for c in chunks).encode("utf-8")


def quota_body():
    d = [{"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]},
         {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "37s"}]
    return json.dumps({"error": {"code": 429, "message": "Resource has been exhausted.", "status": "RESOURCE_EXHAUSTED", "details": d}}).encode("utf-8")


class Fake(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *a):
        pass

    def _reply(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if "/models" in self.path:
            time.sleep(LIST_DELAY[0])
            ms = [{"name": "models/" + m, "supportedGenerationMethods": ["generateContent", "streamGenerateContent"]} for m in MODELS]
            return self._reply(200, json.dumps({"models": ms}).encode("utf-8"))
        self._reply(404, b"{}")

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        model = re.search(r"/models/([^:/?]+)", self.path).group(1)
        if "streamGenerateContent" not in self.path:
            time.sleep(PROBE_DELAY[0])
            return self._reply(200, json.dumps({"candidates": [{"content": {"parts": [{"text": "OK"}]}}]}).encode("utf-8"))
        LOG.append(model)
        mode = BEHAVE.get(model, "ok")
        if mode == "503":
            return self._reply(503, json.dumps({"error": {"code": 503, "message": "The model is overloaded.", "status": "UNAVAILABLE"}}).encode("utf-8"))
        if mode == "429":
            return self._reply(429, quota_body())
        if mode == "stall":
            time.sleep(STALL[0])
        self._reply(200, sse({"candidates": [{"content": {"parts": [{"text": "תשובה "}]}}]},
                             {"candidates": [{"content": {"parts": [{"text": "מלאה"}]}, "finishReason": "STOP"}]}), "text/event-stream")


class Quiet(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass


fake = Quiet(("127.0.0.1", 0), Fake)
fake.daemon_threads = True
threading.Thread(target=fake.serve_forever, daemon=True).start()
os.environ["HEVANTI_GEMINI_URL"] = f"http://127.0.0.1:{fake.server_address[1]}/v1beta"

sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import live_transcribe as L  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:600]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


# ---------------------------------------------------------------------------------------- 1. the numbers and the sums
check("a live question tries at most 2 models", L.GEMINI_LIVE_MODELS == 2, L.GEMINI_LIVE_MODELS)
check("finding the models for a live question takes 8 seconds at most", L.PROBE_LIVE_S == 8, L.PROBE_LIVE_S)
check("a live question gives up within 25 seconds of waiting for the answer to start", L.GEMINI_LIVE_DEADLINE_S == 25, L.GEMINI_LIVE_DEADLINE_S)
check("the start limit of a live question is 15 seconds", L.GEMINI_START_S == 15, L.GEMINI_START_S)
check("a whole lecture: 60 seconds to start, 90 in all", (L.GEMINI_TASK_START_S, L.GEMINI_TASK_DEADLINE_S) == (60, 90), (L.GEMINI_TASK_START_S, L.GEMINI_TASK_DEADLINE_S))
check("the silence limit between pieces of an answer is 45 seconds, apart from the start limit", L.GEMINI_READ_S == 45 and L.GEMINI_READ_S != L.GEMINI_START_S, L.GEMINI_READ_S)
check("the start limit fits in the total (a live try may start as late as the total allows)", L.GEMINI_START_S < L.GEMINI_LIVE_DEADLINE_S and L.GEMINI_TASK_START_S < L.GEMINI_TASK_DEADLINE_S)
check("finding the models and one start fit in the live total (8 + 15 <= 25)", L.PROBE_LIVE_S + L.GEMINI_START_S <= L.GEMINI_LIVE_DEADLINE_S)
check("a whole lecture may wait longer than a live question, in start and in total", L.GEMINI_TASK_START_S > L.GEMINI_START_S and L.GEMINI_TASK_DEADLINE_S > L.GEMINI_LIVE_DEADLINE_S)
src = open(os.path.join(HERE, "System", "Program", "live_transcribe.py"), encoding="utf-8").read()
ask_src = src[src.index("def _ask(self, d):"):src.index("def _upload(self, name):")]
check("the question handler uses the start limits, the models limit and the total (not numbers of its own)",
      all(w in ask_src for w in ("GEMINI_TASK_START_S", "GEMINI_START_S", "GEMINI_LIVE_MODELS", "GEMINI_LIVE_DEADLINE_S", "GEMINI_TASK_DEADLINE_S", "quick=not task")))

# ---------------------------------------------------------------------------------------- 2. through the server
L.save_settings(math={"key": L.keep_secret(KEY), "ask": True})
reader = L.math_reader()
app = L.APP if getattr(L, "APP", None) is not None else L.App()
L.APP = app
srv = L.AppServer()
check("server started", srv.start(), srv.url)


def reset(cached=True):
    BEHAVE.clear()
    del LOG[:]
    LIST_DELAY[0] = PROBE_DELAY[0] = 0.0
    STALL[0] = 3.5
    reader.cool.clear()
    L.probe_cache_drop()
    if cached:
        reader.order, reader.model, reader.misses, reader.quota_err = list(MODELS), MODELS[0], 0, None
    else:
        reader.order, reader.model, reader.misses, reader.quota_err, reader.quota_until = [], "", 0, None, 0.0


def ask(**kw):
    payload = dict({"context": "מה זה גבול?", "question": "מה זה גבול?"}, **kw)
    req = urllib.request.Request(srv.url + "api/ask", method="POST", headers={"Content-Type": "application/json", "X-BZM": "1"},
                                 data=json.dumps(payload).encode("utf-8"))
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8"), time.time() - t0
    except urllib.error.HTTPError as x:
        return x.code, x.read().decode("utf-8"), time.time() - t0


# a list of models that never answers: a live question stops looking after PROBE_LIVE_S
reset(cached=False)
LIST_DELAY[0] = 14.0
code, body, sec = ask()
check("a live question: a list of models that never answers ends after about PROBE_LIVE_S, with an error to try again",
      code == 400 and "לא ענה בזמן" in json.loads(body).get("error", "") and L.PROBE_LIVE_S - 1 <= sec <= L.PROBE_LIVE_S + 3, (code, body[:120], sec))
check("...and no question reached any model", LOG == [], LOG)
LIST_DELAY[0] = 0.0

# the start limit is what is left of the total, never more
reset(cached=False)
saved = (L.GEMINI_START_S, L.GEMINI_LIVE_DEADLINE_S)
L.GEMINI_START_S, L.GEMINI_LIVE_DEADLINE_S = 15, 5.0
PROBE_DELAY[0] = 1.5
STALL[0] = 8.0   # (far longer than what is left of the total, so a slow computer cannot let it answer in time)
BEHAVE[MODELS[0]] = "stall"
code, body, sec = ask()
L.GEMINI_START_S, L.GEMINI_LIVE_DEADLINE_S = saved
check("finding the models takes part of the total: the first try waits only for what is left, not the whole start limit",
      code == 400 and "לא ענה בזמן" in json.loads(body).get("error", "") and sec < 5.5 and LOG == [MODELS[0]], (code, body[:100], sec, LOG))

# a whole lecture has a start limit of its own: a slow start that a live question gives up on, it waits for
reset()
L.GEMINI_START_S = 1.0
BEHAVE[MODELS[0]] = "stall"
BEHAVE[MODELS[1]] = "stall"
BEHAVE[MODELS[2]] = "stall"   # (since 16.12.2026 a slow model is followed by the light one: it is slow here too)
code, body, sec = ask()
check("a live question gives up on a model that starts after 3.5 seconds when its start limit is 1 second", code == 400, (code, body[:100]))
reset()
L.GEMINI_START_S = 1.0
BEHAVE[MODELS[0]] = "stall"
code, body, sec = ask(task="summary")
L.GEMINI_START_S = saved[0]
check("...the same slow start in a whole lecture is waited for (its own, longer start limit)", code == 200 and "תשובה מלאה" in body and LOG == [MODELS[0]], (code, body[:100], LOG))

# the light model: once more, only after the quota
reset()
BEHAVE[MODELS[0]] = BEHAVE[MODELS[1]] = "429"
code, body, sec = ask()
check("the quota stopped both models: the light model is tried once more, and it answers", code == 200 and "תשובה מלאה" in body and LOG == MODELS, (code, body[:100], LOG))
reset()
BEHAVE[MODELS[0]] = BEHAVE[MODELS[1]] = "503"
code, body, sec = ask()
check("the first model busy (not the quota): the light model is next, and it answers (16.12.2026)", code == 200 and LOG == [MODELS[0], MODELS[2]], (code, LOG))
reset()
BEHAVE[MODELS[0]] = "503"
BEHAVE[MODELS[1]] = "429"
code, body, sec = ask()
check("one busy and one over the quota: the light model comes right after the busy one and answers", code == 200 and LOG == [MODELS[0], MODELS[2]], (code, LOG))
reset()
BEHAVE[MODELS[0]] = BEHAVE[MODELS[1]] = BEHAVE[MODELS[2]] = "429"
code, body, sec = ask()
check("the quota stopped all three: three tries at most (the light one only once)", code == 429 and len(LOG) == 3 and json.loads(body).get("quota") is True, (code, LOG, body[:100]))
check("...and the student is told how long to wait", json.loads(body).get("wait", 0) >= 30, body[:200])

# the quota is the error the student can act on, when it stopped one of the tries
reset()
BEHAVE[MODELS[0]] = "429"
BEHAVE[MODELS[1]] = "503"
BEHAVE[MODELS[2]] = "503"
code, body, sec = ask()
check("a model over the quota and a busy model (and a busy light one): the answer is the quota, not 'busy'", code == 429 and json.loads(body).get("quota") is True, (code, body[:150]))

# a model that said "quota" rests: the next question does not ask it again at once
reset()
BEHAVE[MODELS[0]] = "429"
ask()
del LOG[:]
BEHAVE.clear()
code, body, sec = ask()
check("a model that hit the quota rests: the next question goes to another one", code == 200 and MODELS[0] not in LOG, (code, LOG))

# a live answer cut by a busy Google (7.12.2026): the next model had the whole start limit (15 s) on top of the 25 s total; it has its own short one now
class _Reader:
    def models_to_try(self, key, quick=True):
        return ["m-cut", "m-next", "m-lite"]

    def worked(self, m):
        pass

    def failed(self, m, e):
        pass


_waits, _real_stream = [], L.gemini_stream
L.gemini_stream = lambda key, model, body, usage=None, timeout=None, read_timeout=None, info=None: (_waits.append((model, timeout)), iter(["שלום"]))[1]
_live = L._ask_again(_Reader(), "k", {}, "m-cut", False)
_task = L._ask_again(_Reader(), "k", {}, "m-cut", True)
L.gemini_stream = _real_stream
check("a cut live answer: the next model has GEMINI_LIVE_RETRY_S (8 s) to start, not the whole start limit",
      _waits and _waits[0] == ("m-next", L.GEMINI_LIVE_RETRY_S) and L.GEMINI_LIVE_RETRY_S == 8 and _live and _live[1] == "שלום", (_waits, _live and _live[:3]))
check("...shorter than the first try's start limit, and the cut answer plus the retry fit in about 25 + 8 seconds", L.GEMINI_LIVE_RETRY_S < L.GEMINI_START_S)
check("a cut whole-lecture task keeps its long start limit", len(_waits) == 2 and _waits[1][1] == L.GEMINI_TASK_START_S, _waits)

srv.stop()
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
