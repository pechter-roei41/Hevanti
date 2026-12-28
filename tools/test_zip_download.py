"""The quick draft's model download (System/Program/live_transcribe.py), against a made-up server. The bug of 30.11.2026: on a slow
line one read of a whole file timed out, the error went to the log only, and nothing was said or tried again. Any OS:
  PYTHONUTF8=1 python tools/test_zip_download.py"""
import http.server
import os
import sys
import tempfile
import threading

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


DATA = {f: (f.encode() * 40000)[:200000] for f in L.ZIP_FILES}   # 200 KB each: several 64 KB pieces
L.ZIP_SHA = {f: __import__("hashlib").sha256(d).hexdigest() for f, d in DATA.items()}   # the pins of the made-up files
mode = {"cut_first": True, "always_cut": False, "seen": {}, "ranges": []}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        name = self.path.rsplit("/", 1)[-1]
        data = DATA[name]
        rng = self.headers.get("Range")
        start = int(rng.split("=")[1].rstrip("-")) if rng else 0
        mode["ranges"].append((name, start))
        first = name not in mode["seen"]
        mode["seen"][name] = True
        if start:
            self.send_response(206)
        else:
            self.send_response(200)
        body = data[start:]
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if mode["always_cut"] or (mode["cut_first"] and first and name == L.ZIP_FILES[1]):
            self.wfile.write(body[:50000])   # the line drops half way through
            self.wfile.flush()
            self.close_connection = True
            return
        self.wfile.write(body)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
L.HF = f"http://127.0.0.1:{srv.server_address[1]}"
L.ZIP_RETRY_WAITS = (0, 0)
said = []
L.log = lambda m: said.append(m)
L.APP = None


def fresh():
    L.MODEL_DIR = tempfile.mkdtemp()
    said.clear()
    mode["seen"].clear()
    mode["ranges"].clear()


# 1. the line drops once: said, tried again, goes on from what arrived, the model is whole
fresh()
ok = L.zip_download()
check("a cut line: the model is there after the second try", ok and L.zip_ready())
check("every file is whole", all(open(os.path.join(L.zip_dir(), f), "rb").read() == DATA[f] for f in L.ZIP_FILES))
check("the student is told it did not work and that it is tried again",
      any("לא הצלחתי להוריד" in m and "ננסה שוב" in m for m in said), said)
check("the transcript is said to go on", any("התמלול הרגיל ממשיך" in m for m in said))
check("the second try asked only for the rest (Range)", any(n == L.ZIP_FILES[1] and s > 0 for n, s in mode["ranges"]), mode["ranges"])
check("it says when the draft is working", any("ירדה ופועלת" in m for m in said))
check("no .part file is left", not any(f.endswith(".part") for f in os.listdir(L.zip_dir())))

# 2. a finished file is not fetched again
fresh()
os.makedirs(L.zip_dir())
done = L.ZIP_FILES[0]
open(os.path.join(L.zip_dir(), done), "wb").write(DATA[done])
mode["cut_first"] = False
check("a finished file is kept", L.zip_download() and not any(n == done for n, s in mode["ranges"]), mode["ranges"])

# 3. the line always drops: three tries, a final message, False, the partial file is kept
fresh()
mode["always_cut"] = True
check("a line that always drops: False", L.zip_download() is False and not L.zip_ready())
check("three tries were made", len([1 for n, s in mode["ranges"] if n == L.ZIP_FILES[0]]) == 3, mode["ranges"])
check("the final message says it will be tried again next lecture", any("בהרצאה הבאה ננסה שוב" in m for m in said), said)
check("a part of the file is kept for the next time", os.path.exists(os.path.join(L.zip_dir(), L.ZIP_FILES[0] + ".part")))

# 4. the next run goes on from the part
mode["always_cut"] = False
said.clear()
mode["ranges"].clear()
check("the next run finishes it", L.zip_download() and L.zip_ready())
check("... from the kept part", any(n == L.ZIP_FILES[0] and s > 0 for n, s in mode["ranges"]), mode["ranges"])

srv.shutdown()
print("all passed" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
