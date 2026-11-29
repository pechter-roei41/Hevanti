"""Every GET under /api that the pages use answers 200 with valid JSON for a browser that has the cookie, and 403 without it;
a POST without X-BZM is refused (29.11.2026). The addresses are found in the pages themselves (app.html, mini.html, quick.html, player.html,
ask.js), so a new one is checked without anyone adding it here. No browser, no key, no network.   python tools/test_api_smoke.py"""
import glob
import http.client
import json
import os
import re
import sys
import urllib.parse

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


# 1. the addresses the pages use
used = set()
for f in glob.glob(os.path.join(pagekit.PROGRAM, "*.html")) + glob.glob(os.path.join(pagekit.PROGRAM, "*.js")):
    if os.path.basename(f).startswith("katex"):
        continue
    with open(f, encoding="utf-8") as fh:
        used |= set(re.findall(r"""["'`](/api/[a-z_]+)""", fh.read()))
src = open(os.path.join(pagekit.PROGRAM, "live_transcribe.py"), encoding="utf-8").read()
get_src = src[src.index("def do_GET(self):"):src.index("def do_POST(self):")]
post_src = src[src.index("def do_POST(self):"):src.index("def _ask(self, d):")]
GET = set(re.findall(r'p == "(/api/[a-z_]+)"', get_src))
POST = set(re.findall(r'p == "(/api/[a-z_]+)"', post_src))
check("the pages use some addresses under /api", len(used) >= 10, sorted(used))
check("no page uses an address the server does not know", used <= GET | POST, sorted(used - GET - POST))
to_check = sorted(used & GET)
print("GET addresses used by the pages:", ", ".join(to_check))

# 2. a server that needs the secret
srv = L.AppServer()
assert srv.start()
port = srv.httpd.server_address[1]
L.REQUIRE_TOKEN[port] = True
tok = srv.token


def req(method, path, cookie=None, bzm=None, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    h = {"Host": f"127.0.0.1:{port}"}
    if cookie:
        h["Cookie"] = "bzm=" + cookie
    if bzm:
        h["X-BZM"] = "1"
    data = None
    if body is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(body)
    c.request(method, path, body=data, headers=h)
    r = c.getresponse()
    out = (r.status, r.read())
    c.close()
    return out


Q = urllib.parse.quote
SAMPLE = {   # the question each address needs (made-up library: see pagekit.py)
    "/api/course": f"?c={Q(pagekit.COURSE)}", "/api/marks": f"?c={Q(pagekit.COURSE)}", "/api/course_text": f"?c={Q(pagekit.COURSE)}",
    "/api/transcript": f"?f={Q(pagekit.NEWEST)}", "/api/search": f"?q={Q('שרשרת')}&c={Q(pagekit.COURSE)}",
    "/api/live": "?since=0", "/api/suggest": f"?c={Q(pagekit.COURSE)}", "/api/slide_text": "?n=x.jpg",
}
# a recording is not open, so /api/state has nothing to say: its answer is a 404 with {"none": true} (the player asks it only when there is one)
EXPECT = {"/api/state": 404}
for path in to_check:
    q = SAMPLE.get(path, "")
    st, body = req("GET", path + q)
    check(f"GET {path}: without the cookie it is refused", st == 403, st)
    st, body = req("GET", path + q, cookie=tok)
    want = EXPECT.get(path, 200)
    try:
        data = json.loads(body.decode("utf-8"))
        ok_json = isinstance(data, (dict, list))
    except ValueError:
        ok_json = False
    check(f"GET {path}: with the cookie it answers {want} and valid JSON", st == want and ok_json, (st, body[:120]))

# 3. a command without X-BZM is refused, and with it (and the cookie) it goes through
for path in sorted(used & POST):
    st, _ = req("POST", path, cookie=tok, bzm=False, body={})
    if path == "/api/place":   # (where you are in a recording: harmless by design, it needs the cookie but not X-BZM)
        check(f"POST {path}: needs the cookie only", st in (200, 204), st)
    else:
        check(f"POST {path}: without X-BZM it is refused", st == 403, st)
    st, _ = req("POST", path, body={}, bzm=True)
    check(f"POST {path}: without the cookie it is refused", st == 403, st)
st, _ = req("POST", "/api/cmd", cookie=tok, bzm=True, body={"action": "nothing"})
check("POST /api/cmd with the cookie and X-BZM goes through", st == 200, st)
srv.stop()
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
