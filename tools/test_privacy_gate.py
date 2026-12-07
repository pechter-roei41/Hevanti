"""The privacy gate of the server, tested by its rules and not only by its result (29.11.2026):
the server listens on 127.0.0.1 only; a page and everything it shows need the secret of the run (the cookie that ?bzm= becomes);
another site, another Host name and a wrong or empty secret get 403; the secret is never put in an address or a refusal page.
No browser, no key, no network.   python tools/test_privacy_gate.py"""
import http.client
import time
import urllib.parse
import json
import os
import sys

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


srv = L.AppServer()
assert srv.start()
port = srv.httpd.server_address[1]
L.REQUIRE_TOKEN[port] = True
tok = srv.token


def req(method, path, headers=None, body=None):
    """One request, no redirect followed. Returns (status, headers dict (lower-case keys), body bytes)."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    h = {"Host": f"127.0.0.1:{port}"}
    h.update(headers or {})
    data = json.dumps(body) if body is not None else None
    if data is not None:
        h["Content-Type"] = "application/json"
    c.request(method, path, body=data, headers=h)
    r = c.getresponse()
    out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
    c.close()
    return out


COOKIE = {"Cookie": "bzm=" + tok}
PAGES = ["/", "/index.html", "/mini", "/quick", "/player"]
DATA = ["/api/app", "/api/library", "/api/live", "/shot/x.jpg", "/media"]

# 1. where it listens
check("the server listens on 127.0.0.1 only", srv.httpd.server_address[0] == "127.0.0.1", srv.httpd.server_address)
check("its address says 127.0.0.1", srv.url.startswith("http://127.0.0.1:"), srv.url)
check("the secret of the run is long and random", len(tok) >= 24 and tok != L.AppServer().__dict__.get("token", ""), len(tok))

# 2. without the secret
for p in PAGES:
    st, h, b = req("GET", p)
    check(f"page {p}: no cookie and no ?bzm= -> 403", st == 403, st)
    check(f"page {p}: the refusal page does not show the secret", tok.encode() not in b and "set-cookie" not in h)
for p in DATA:
    st, h, b = req("GET", p)
    check(f"{p}: no cookie -> 403", st == 403, st)
for bad in ("", "x", tok[:-1], tok + "x", tok.upper() if tok.upper() != tok else tok[::-1]):
    st, h, _ = req("GET", "/api/app", {"Cookie": "bzm=" + bad})
    check(f"/api/app: a wrong or empty secret ({bad[:6]!r}...) -> 403", st == 403, st)
st, h, _ = req("GET", "/api/app", {"Cookie": "other=" + tok})
check("/api/app: the secret under another cookie name -> 403", st == 403, st)
st, h, _ = req("GET", "/api/app?bzm=" + tok)
check("/api/app: the secret in the address of an API call does not count (only pages take it) -> 403", st == 403, st)

# 3. a page with the right ?bzm=: the cookie, then the same address without it
for p in PAGES:
    st, h, b = req("GET", p + "?bzm=" + tok + "&keep=1")
    loc = h.get("location", "")
    check(f"page {p}: right ?bzm= -> 302", st == 302, st)
    check(f"page {p}: the address it goes to has no secret and keeps the other parts", tok not in loc and loc == p + "?keep=1", loc)
    sc = h.get("set-cookie", "")
    check(f"page {p}: the cookie is the secret, HttpOnly, SameSite, only for us", sc.startswith("bzm=" + tok) and "HttpOnly" in sc and "SameSite=" in sc and "Path=/" in sc, sc)
    check(f"page {p}: the answer is not kept by the browser or any cache", h.get("cache-control") == "no-store", h)
st, h, b = req("GET", "/?bzm=" + tok)
check("the address it goes to has no '?' when nothing else was asked", h.get("location") == "/", h.get("location"))
for bad in ("x", tok[:-1], ""):
    st, h, b = req("GET", "/?bzm=" + bad)
    check(f"page /: a wrong ?bzm= ({bad[:4]!r}) -> 403 and no cookie", st == 403 and "set-cookie" not in h, (st, h.get("set-cookie")))

# 4. with the cookie
for p in ("/", "/mini", "/quick"):
    st, h, b = req("GET", p, COOKIE)
    check(f"page {p}: with the cookie -> 200 and a page", st == 200 and b"<" in b[:200], st)
    check(f"page {p}: the secret is not written into the page", tok.encode() not in b)
st, h, b = req("GET", "/api/app", COOKIE)
check("/api/app with the cookie -> 200", st == 200, st)
check("/api/app does not hand out the secret", tok.encode() not in b)

# 5. another Host name (a page that points its name at 127.0.0.1) is not served
for host in ("evil.example", f"evil.example:{port}", "127.0.0.1.evil.example", "192.168.1.5"):
    st, h, _ = req("GET", "/api/app", dict(COOKIE, Host=host))
    check(f"Host {host}: refused even with the cookie", st in (400, 403, 421), st)

# 6. another site: the browser marks its requests
st, h, _ = req("GET", "/api/app", dict(COOKIE, **{"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "cors"}))
check("a request marked cross-site is refused, even with the cookie", st == 403, st)
st, h, _ = req("GET", "/api/app", dict(COOKIE, **{"Sec-Fetch-Site": "same-site"}))
check("a request marked same-site (another port or name of this computer) is refused", st == 403, st)
st, h, _ = req("GET", "/api/app", dict(COOKIE, **{"Sec-Fetch-Site": "same-origin"}))
check("our own page's request (same-origin) goes through", st == 200, st)
st, h, _ = req("POST", "/api/cmd", dict(COOKIE, **{"X-BZM": "1", "Origin": "https://evil.example"}), {"action": "nothing"})
check("a command from another site's address is refused, even with the cookie and X-BZM", st == 403, st)
st, h, _ = req("POST", "/api/cmd", dict(COOKIE, **{"X-BZM": "1", "Origin": f"http://127.0.0.1:{port + 1}"}), {"action": "nothing"})
check("a command from another port of this computer is refused", st == 403, st)
st, h, _ = req("POST", "/api/cmd", dict(COOKIE, **{"X-BZM": "1", "Origin": f"http://127.0.0.1:{port}"}), {"action": "nothing"})
check("a command from our own address goes through", st == 200, st)
st, h, _ = req("POST", "/api/cmd", dict(COOKIE, **{"X-BZM": "0"}), {"action": "nothing"})
check("a command with X-BZM other than 1 is refused", st == 403, st)

# 6b. (7.12.2026) the commands and odd requests that were not tested: no cookie, no X-BZM at all, a Host with no port, a secret or a cookie
# that is not ASCII (hmac.compare_digest raises on it), a Content-Length that is negative or too big
st, h, _ = req("POST", "/api/cmd", {"X-BZM": "1", "Origin": f"http://127.0.0.1:{port}"}, {"action": "nothing"})
check("a command with X-BZM but no cookie is refused", st == 403, st)
st, h, _ = req("POST", "/api/cmd", dict(COOKIE), {"action": "nothing"})
check("a command with the cookie but no X-BZM at all is refused", st == 403, st)
st, h, _ = req("POST", "/api/place", dict(COOKIE), {"pos": 1})
check("the one command without X-BZM (where you are in a recording) still needs the cookie: with it, it goes through", st in (200, 204), st)
st, h, _ = req("POST", "/api/place", {}, {"pos": 1})
check("...and without the cookie it is refused", st == 403, st)
st, h, _ = req("GET", "/api/app", dict(COOKIE, Host="127.0.0.1"))
check("Host 127.0.0.1 with no port is ours", st == 200, st)
st, h, _ = req("GET", "/api/app", dict(COOKIE, Host="localhost.evil.example"))
check("a Host that only starts with localhost is refused", st in (400, 403, 421), st)
st, h, _ = req("GET", "/?bzm=" + urllib.parse.quote("סוד" + tok[3:]))
check("page /: a ?bzm= that is not ASCII -> 403 (not an error page), no cookie", st == 403 and "set-cookie" not in h, (st, h.get("set-cookie")))
st, h, _ = req("GET", "/api/app", {"Cookie": "bzm=" + urllib.parse.quote("סוד")})
check("/api/app: a cookie that is not ASCII (quoted) -> 403", st == 403, st)
import socket  # noqa: E402


def raw(lines, wait=6):
    """Send a request by hand (http.client would fix the headers) and return the status line, or '' when nothing came within `wait` seconds."""
    s = socket.create_connection(("127.0.0.1", port), timeout=wait)
    try:
        s.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("utf-8"))
        return s.recv(200).split(b"\r\n", 1)[0].decode("latin-1")
    except socket.timeout:
        return ""
    finally:
        s.close()


st = raw([f"GET /api/app HTTP/1.1", f"Host: 127.0.0.1:{port}", "Cookie: bzm=\u05e1\u05d5\u05d3"])
check("/api/app: a raw cookie in Hebrew (UTF-8) -> 403, not a broken connection", " 403 " in st, st)
t0 = time.time()
st = raw(["POST /api/cmd HTTP/1.1", f"Host: 127.0.0.1:{port}", "Cookie: bzm=" + tok, "X-BZM: 1", "Content-Type: application/json", "Content-Length: -5"])
check("a command with a negative Content-Length answers at once (it used to wait for the connection to close)", st.startswith("HTTP/1.") and time.time() - t0 < 3, (st, time.time() - t0))
st = raw(["POST /api/cmd HTTP/1.1", f"Host: 127.0.0.1:{port}", "Cookie: bzm=" + tok, "X-BZM: 1", "Content-Type: application/json", "Content-Length: 99999999999"])
check("a command that says it is huge is answered without reading it", st.startswith("HTTP/1."), st)
st = raw(["POST /api/cmd HTTP/1.1", f"Host: 127.0.0.1:{port}", "Cookie: bzm=" + tok, "X-BZM: 1", "Content-Length: abc"])
check("a Content-Length that is not a number is answered, not left hanging", st.startswith("HTTP/1."), st)
st, h, _ = req("GET", "/api/app", COOKIE)
check("...and the server still answers after all of these", st == 200, st)

# 7. two runs, two secrets; one run's secret does not open the other's server
srv2 = L.AppServer()
assert srv2.start()
port2 = srv2.httpd.server_address[1]
L.REQUIRE_TOKEN[port2] = True
check("a second run has its own port and its own secret", port2 != port and srv2.token != tok)
c = http.client.HTTPConnection("127.0.0.1", port2, timeout=15)
c.request("GET", "/api/app", headers={"Host": f"127.0.0.1:{port2}", "Cookie": "bzm=" + tok})
r = c.getresponse()
r.read()
c.close()
check("the secret of one run does not open another run's server", r.status == 403, r.status)
srv2.stop()

# 8. the switch for tools that read the API is off unless asked
check("the gate is not turned off by default", L.REQUIRE_TOKEN.get(port) is True)

# 9. the Panopto bookmark (30.11.2026): it runs in the student's own browser tab, which has no secret. /send may only OFFER a link:
# the question at home says it came from a link, nothing starts, nothing is shown back, and no cookie is handed out.
NAV = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}
MP4 = "https://uni.cloud.panopto.eu/Panopto/Podcast/x.mp4?token=abc"
import urllib.parse  # noqa: E402
L.APP.pending = None
st, h, b = req("GET", "/send?" + urllib.parse.urlencode({"rec": MP4, "name": "הרצאה 5"}), NAV)
p = L.APP.pending
check("bookmark: /send from the Panopto tab, no cookie -> 200", st == 200, (st, b[:200]))
check("bookmark: the link waits as an offer marked 'from a link', with its name", p and p["source"] == MP4 and p["via"] == "link" and p["title"] == "הרצאה 5", p)
check("bookmark: no session was started by it", L.APP.session is None)
check("bookmark: no cookie and no secret in the answer", "set-cookie" not in h and tok.encode() not in b, h)
check("bookmark: the answer cannot be put in a frame", h.get("x-frame-options") == "DENY", h)
MP4B = "https://uni.cloud.panopto.eu/Panopto/Podcast/y.mp4"
brought_at = L.APP._link_t
st, h, b = req("GET", "/send?" + urllib.parse.urlencode({"rec": MP4B, "name": "הרצאה 6"}), NAV)
p = L.APP.pending
check("bookmark: a second link within LINK_GAP_S replaces the waiting offer (the student pressed it on the right recording)",
      st == 200 and p and p["source"] == MP4B and p["via"] == "link" and p["title"] == "הרצאה 6", (st, p))
check("...but does not bring Hevanti to the front again (another site cannot keep doing that)", L.APP._link_t == brought_at, (L.APP._link_t, brought_at))
check("...and still starts nothing", L.APP.session is None)
L.APP._link_t = -1e9
for bad in ("http://uni.panopto.eu/x.mp4", "javascript:alert(1)", "file:///C:/x.mp4", "", "https://" + "a" * 9000 + "/x"):
    L.APP.pending = None
    st, h, b = req("GET", "/send?" + urllib.parse.urlencode({"rec": bad}), NAV)
    check(f"bookmark: a link that is not https ({bad[:12]!r}) is not offered", st == 400 and L.APP.pending is None, (st, L.APP.pending))
L.APP.pending = None
st, h, _ = req("GET", "/send?" + urllib.parse.urlencode({"rec": MP4}), {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "no-cors", "Sec-Fetch-Dest": "image"})
check("bookmark: another site's picture or request to /send is refused and offers nothing", st == 403 and L.APP.pending is None, (st, L.APP.pending))
st, h, _ = req("HEAD", "/send?" + urllib.parse.urlencode({"rec": MP4}), NAV)
check("bookmark: a HEAD request offers nothing", L.APP.pending is None, L.APP.pending)
st, h, _ = req("POST", "/send?" + urllib.parse.urlencode({"rec": MP4}), {"X-BZM": "1"}, {})
check("bookmark: a POST to /send is refused and offers nothing", st == 403 and L.APP.pending is None, (st, L.APP.pending))
st, h, b = req("GET", "/")
check("bookmark: an old bookmark (/#rec=) is passed on to /send from the refusal page", st == 403 and b"location.replace('/send?'" in b and b"#rec=" in b, b[-200:])
L.APP.pending = None
check("bookmark: the page's bookmark sends to /send", 'H+"/send?rec="' in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "System", "Program", "app.html"), encoding="utf-8").read())

srv.stop()
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
