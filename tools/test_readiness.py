"""Regression checks for the fixes of the readiness review (6.12.2026), in a real page against the real server (made-up library):
- the saved lecture shows no summary/quiz/formula cards (removed 6.12.2026), only the line about the AI app;
- a lecture named "הרצאה 3" is not titled "הרצאה N: הרצאה 3";
- the Hebrew placeholder of the key box reads right to left (the key itself is typed left to right);
- a link offered by the Panopto bookmark (/send) has its focus on "ביטול": Enter cancels it, it is never accepted by itself;
- no page shows the microphone icon (Hevanti never uses the microphone), and the start button says "התחלת הרצאה".
Needs Playwright and Edge, Chrome or HEVANTI_TEST_CHROMIUM; the static checks run without them.
  python tools/test_readiness.py"""
import http.client
import os
import sys
import tempfile
import time
import urllib.parse

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROG = os.path.join(HERE, "System", "Program")
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:300]))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def read(name):
    with open(os.path.join(PROG, name), encoding="utf-8") as f:
        return f.read()


# 1. static: no microphone icon, one name for the start action
MIC = 'rect x="9" y="3" width="6" height="11" rx="3"'
for page in ("app.html", "mini.html", "quick.html", "player.html"):
    src = read(page)
    check(f"{page}: no microphone icon", MIC not in src)
    check(f"{page}: the start action is never 'התחל הרצאה' or 'התחל תמלול'", "התחל הרצאה" not in src and "התחל תמלול" not in src)
check("mini.html: the idle start button says 'התחלת הרצאה'", 'id="idleStart">התחלת הרצאה' in read("mini.html"))
check("quick.html: the start button says 'התחלת הרצאה'", "התחלת הרצאה" in read("quick.html"))

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    import _browser
    if _browser.missing("the page checks: playwright is not installed"):
        fails.append("no browser")
    print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
    sys.exit(1 if fails else 0)
import _browser
_browser.quiet_close()

TMP = tempfile.mkdtemp()
os.environ["BZM_DATA_DIR"] = os.path.join(TMP, "data")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "local")
os.environ["BZM_NO_BROWSER"] = "1"
os.makedirs(os.environ["BZM_DATA_DIR"])
os.makedirs(os.environ["LOCALAPPDATA"])
sys.path.insert(0, PROG)
import live_transcribe as L  # noqa: E402

COURSE = "מבוא לבדיקות"


def lecture(name, lines, age):
    d = os.path.join(L.LIB_DIR, COURSE, name)
    os.makedirs(os.path.join(d, "שקופיות"), exist_ok=True)
    rows = ["# תמלול הרצאה (עברית) - התחלה 2026-11-20 10:00"]
    rows += [f"[10:{i // 60:02d}:{i % 60:02d} | +0:{i // 60:02d}:{i % 60:02d}] משפט מספר {i} על נגזרות וגבולות." for i in range(lines)]
    p = os.path.join(d, name + ".txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(rows) + "\n")
    t = time.time() - age
    os.utime(p, (t, t))


lecture("ריקה", 0, 400)
lecture("קצרה", 1, 300)
lecture("ארוכה", 40, 200)
lecture("הרצאה 3", 5, 100)
L.save_settings(consent_ok=True, math={"key": L.keep_secret("AQ.fake"), "ask": True})
L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"
srv = L.AppServer()
assert srv.start()
url = srv.url.rstrip("/")
port = srv.httpd.server_address[1]


def launch(p):
    exe = os.environ.get("HEVANTI_TEST_CHROMIUM")
    for kw in ([{"executable_path": exe, "args": ["--no-sandbox"]}] if exe else []) + [{"channel": "msedge"}, {"channel": "chrome"}, {}]:
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:
            continue
    return None


STUDY = """() => { const q = s => document.querySelector(s); const shown = e => !!e && !e.hidden && e.getClientRects().length > 0;
  return {cards: document.querySelectorAll('[data-study], .tile').length, ask: q('#pastAskFold').open}; }"""

with sync_playwright() as p:
    b = launch(p)
    if b is None:
        import _browser
        if _browser.missing("the page checks: no browser for Playwright"):
            fails.append("no browser")
        print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
        sys.exit(1 if fails else 0)
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, locale="he-IL")
    pg = ctx.new_page()
    pg.add_init_script("localStorage.setItem('bzm.consent','1');localStorage.setItem('bzm.tipSet','1');localStorage.setItem('bzm.noLiveTip','1')")
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(url + "/")
    pg.wait_for_timeout(1200)

    def open_lecture(name):
        # (the title says "טוען..." from here until this lecture has loaded, so the wait below never sees the previous one)
        pg.evaluate("h => { const t = document.querySelector('#pastTitle'); if (t) t.textContent = 'טוען...'; location.hash = h; }",
                    "t=" + urllib.parse.quote(COURSE + "/" + name))
        pg.wait_for_function("() => document.querySelector('#vPast') && !document.querySelector('#vPast').hidden", timeout=8000)
        # the folds are set only when the transcript has come from the server (the title stops saying "טוען..."): a fixed
        # wait was too short on a slow CI runner (main, 8.12.2026: the free question looked closed)
        pg.wait_for_function("() => { const t = document.querySelector('#pastTitle'); return t && t.textContent && t.textContent !== 'טוען...'; }", timeout=10000)
        pg.wait_for_timeout(300)
        return pg.evaluate(STUDY)

    # 2. the study cards were removed (6.12.2026): no lecture shows them
    for name in ("ריקה", "קצרה", "ארוכה"):
        s = open_lecture(name)
        check(f"lecture '{name}': no study cards", s["cards"] == 0, s)
        check(f"lecture '{name}': the free question is open (the tab's main action since the cards left)", s["ask"], s)

    # 3. no doubled lecture title
    pg.evaluate("() => { location.hash = ''; }")
    pg.wait_for_timeout(1200)
    home = pg.evaluate("() => document.body.innerText")
    pg.evaluate("h => { location.hash = h; }", "c=" + urllib.parse.quote(COURSE))
    pg.wait_for_timeout(1200)
    course = pg.evaluate("() => document.body.innerText")
    import re
    dup = re.findall(r"הרצאה \d+: הרצאה \d+", home + "\n" + course)
    check("no lecture is titled 'הרצאה N: הרצאה M' (home and course page)", not dup, dup)

    # 4. the key placeholder reads right to left
    pg.evaluate("() => { location.hash = 'settings'; }")
    pg.wait_for_timeout(900)
    d = pg.evaluate("() => { const k = document.querySelector('#mathKey'); return k && [getComputedStyle(k).direction, k.value]; }")
    check("the empty key box reads right to left (its placeholder is Hebrew)", d and d[0] == "rtl" and d[1] == "", d)
    pg.evaluate("() => { const k = document.querySelector('#mathKey'); k.value = 'AIzaTEST'; k.dispatchEvent(new Event('input')); }")
    d = pg.evaluate("() => getComputedStyle(document.querySelector('#mathKey')).direction")
    check("a typed key reads left to right", d == "ltr", d)
    pg.evaluate("() => { const k = document.querySelector('#mathKey'); k.value = ''; }")
    # the Hebrew model is not under "optional" (that line said the opposite of the model's own line, review of 6.12.2026)
    o = pg.evaluate("""() => { const m = document.querySelector('#setModelStat'); const opt = [...document.querySelectorAll('p')].find(p => p.textContent.includes('אופציונלי'));
      return !!m && !!opt && !!(m.compareDocumentPosition(opt) & Node.DOCUMENT_POSITION_FOLLOWING); }""")
    check("settings, advanced: the 'optional' line comes after the Hebrew model, not above it", o, o)

    # 5. a link from the bookmark: focus on cancel, Enter cancels
    pg.evaluate("() => { location.hash = ''; }")
    pg.wait_for_timeout(800)
    L.APP.pending = None
    L.APP._link_t = -1e9
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    c.request("GET", "/send?" + urllib.parse.urlencode({"rec": "https://uni.cloud.panopto.eu/Panopto/Podcast/x.mp4", "name": "הרצאה 9"}),
              headers={"Host": f"127.0.0.1:{port}", "Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"})
    st = c.getresponse().status
    c.close()
    check("the bookmark's /send offers the link", st == 200 and L.APP.pending is not None, (st, L.APP.pending))
    try:
        pg.wait_for_function("() => { const o = document.querySelector('#offer'); return o && !o.hidden; }", timeout=8000)
        pg.wait_for_timeout(300)
        f = pg.evaluate("() => [document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.offer : null, document.activeElement && document.activeElement.textContent.trim()]")
        check("the link offer has its focus on 'ביטול'", f[0] == "", f)
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(1200)
        hid = pg.evaluate("() => document.querySelector('#offer').hidden")
        check("Enter on the link offer cancels it", hid and L.APP.session is None, (hid, L.APP.session))
    except Exception as e:
        check("the link offer is shown at home", False, e)

    # 6. all the pictures of a lecture are deleted while another program holds some: the page says which were not (26.12.2026)
    from PIL import Image
    real_remove = os.remove

    def delete_shots(names, held):
        sd = os.path.join(L.LIB_DIR, COURSE, "ארוכה", "שקופיות")
        for n in names:
            Image.new("RGB", (64, 36), (20, 90, 60)).save(os.path.join(sd, n))

        def remove(p, *a, **k):
            if os.path.basename(str(p)) in held:
                raise PermissionError(13, "held", p)
            return real_remove(p, *a, **k)
        os.remove = remove
        try:
            pg.evaluate("() => { document.querySelector('#toast').textContent = ''; location.hash = ''; }")   # (from home: the same address does not load the lecture again)
            pg.wait_for_function("() => document.querySelector('#vPast').hidden", timeout=8000)
            open_lecture("ארוכה")
            pg.evaluate("() => document.querySelector('#pastDelShots').click()")
            pg.wait_for_function("() => !document.querySelector('#confirm').hidden", timeout=8000)
            pg.click("#confOk")
            pg.wait_for_function("() => document.querySelector('#toast').textContent", timeout=15000)
            return pg.evaluate("() => document.querySelector('#toast').textContent")
        finally:
            os.remove = real_remove
            for n in os.listdir(sd):
                real_remove(os.path.join(sd, n))
    for names, held, want in (
            (("a.jpg", "b.jpg", "c.jpg"), (), "נמחקו 3 צילומים."),
            (("a.jpg", "b.jpg", "c.jpg"), ("b.jpg",), "נמחקו שני צילומים. צילום אחד לא נמחק, אולי הוא פתוח בתוכנה אחרת. סגרו אותה ונסו שוב."),
            (("a.jpg", "b.jpg", "c.jpg"), ("b.jpg", "c.jpg"), "נמחק צילום אחד. שני צילומים לא נמחקו, אולי הם פתוחים בתוכנה אחרת. סגרו אותה ונסו שוב."),
            (("a.jpg", "b.jpg"), ("a.jpg", "b.jpg"), "הצילומים לא נמחקו, אולי הם פתוחים בתוכנה אחרת. סגרו אותה ונסו שוב.")):
        t = delete_shots(names, held)
        check(f"deleting {len(names)} pictures, {len(held)} of them held: the message", t == want, t)
    check("no page error", not errs, errs)
    b.close()

srv.stop()
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
