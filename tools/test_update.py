"""The update check (check_update), against a made-up GitHub on 127.0.0.1 (7.12.2026): no network.

What is checked: a newer version (or the same number with a newer build date) is offered, the same or an older one is not; a tag
that is not a version, a broken answer, an error or a server that does not answer give nothing and raise nothing; turned off in
the settings, no request is made at all; the request carries only Hevanti's name and version (no cookie, no lecture, no key);
and the link the page opens is the project's GitHub page, whatever the answer says.
"""
import http.server
import json
import os
import sys
import tempfile
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "System", "Program"))
TMP = tempfile.mkdtemp()
os.environ["BZM_DATA_DIR"] = os.path.join(TMP, "data")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "local")
os.environ["BZM_NO_BROWSER"] = "1"
os.makedirs(os.environ["BZM_DATA_DIR"])
os.makedirs(os.environ["LOCALAPPDATA"])
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:300]))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


SERVE = {"status": 200, "body": b"{}", "delay": 0}
SEEN = []


class Fake(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        SEEN.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}})
        if SERVE["delay"]:
            threading.Event().wait(SERVE["delay"])
        self.send_response(SERVE["status"])
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(SERVE["body"])))
        self.end_headers()
        self.wfile.write(SERVE["body"])

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
L.RELEASES_URL = f"http://127.0.0.1:{srv.server_address[1]}/repos/x/releases/latest"
L.APP = getattr(L, "APP", None) or L.App()
L.VERSION, L.VERSION_DATE = "2.28", "30.11.2026"
PAGE = f"https://github.com/{L.GITHUB_REPO}/releases/tag/"


def answer(tag, url=None, name="", status=200, raw=None):
    SERVE["status"] = status
    SERVE["body"] = raw if raw is not None else json.dumps({"tag_name": tag, "html_url": url if url is not None else PAGE + tag, "name": name}).encode()
    L.APP.update = None
    del SEEN[:]
    return L.check_update()


L.save_settings(check_updates=True)
u = answer("v2.29", name="הבנתי 2.29")
check("a newer version is offered, with its number, its page and its name", u == {"version": "2.29", "date": "", "url": PAGE + "v2.29", "notes": "הבנתי 2.29"} and L.APP.update == u, u)
check("2.28 -> 3.0 is newer too", answer("v3.0") is not None)
check("2.28 -> 2.28.1 is newer (three parts)", answer("2.28.1") is not None)
check("the same version is not offered", answer("v2.28") is None and L.APP.update is None)
check("an older version is not offered (2.27, 2.9, 1.99)", all(answer(t) is None for t in ("v2.27", "v2.9", "v1.99")))
check("the same number with a newer build date is offered, with the date", (answer("v2.28-20261205") or {}).get("date") == "05.12.2026")
check("the same number built the same day or earlier is not", answer("v2.28-20261130") is None and answer("v2.28-20261101") is None)
check("a tag that is not a version gives nothing", all(answer(t) is None for t in ("latest", "v2.x", "", "v2.28-beta", "2.28; rm -rf")))
check("a link to another site in the answer: the page opens the project's releases page instead",
      (answer("v2.29", url="https://evil.example/hevanti") or {}).get("url") == L.RELEASES_PAGE)
check("no link in the answer: the releases page", (answer("v2.29", url="") or {}).get("url") == L.RELEASES_PAGE)
check("a link that only starts like GitHub (github.com.evil) is not taken",
      (answer("v2.29", url="https://github.com.evil.example/" + L.GITHUB_REPO + "/") or {}).get("url") == L.RELEASES_PAGE)
check("a very long name is cut", len((answer("v2.29", name="א" * 2000) or {}).get("notes", "")) == 300)
check("an error from GitHub (500) gives nothing", answer("v2.29", status=500) is None)
check("a broken answer gives nothing", answer("", raw=b"<html>not json") is None)
try:
    r = answer("", raw=b"[1, 2]")
    check("an answer that is JSON but not an object gives nothing (it raised before)", r is None, r)
except Exception as e:
    check("an answer that is JSON but not an object gives nothing (it raised before)", False, repr(e))
SERVE["delay"] = 0
answer("v2.29")
h = SEEN[0]["headers"] if SEEN else {}
check("the request: one GET to the releases address, nothing added to it", len(SEEN) == 1 and SEEN[0]["path"] == "/repos/x/releases/latest", SEEN)
check("...it says only Hevanti and its version", h.get("user-agent") == "Hevanti/" + L.VERSION, h)
check("...no cookie, no key, no lecture", not any(k in h for k in ("cookie", "authorization", "x-goog-api-key")) and "הרצאה" not in json.dumps(h, ensure_ascii=False), h)

# turned off in the settings (פרטיות): no request at all
L.save_settings(check_updates=False)
r = answer("v9.0")
check("turned off in the settings: nothing is offered and no request is made", r is None and SEEN == [], SEEN)
L.save_settings(check_updates=True)

# a server that does not answer: it gives up (the timeout is 10 s; here the made-up server waits 12)
SERVE["delay"] = 12
r = answer("v2.29")
check("a server that does not answer: nothing, no exception", r is None)
SERVE["delay"] = 0
srv.shutdown()

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.stdout.flush()
os._exit(1 if fails else 0)
