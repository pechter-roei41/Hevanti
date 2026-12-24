"""Every dialog of the app works with the keyboard (audit 12.11.2026, #37): when it opens the focus goes into it and the page behind it
cannot be reached, Tab stays inside it, Escape is its own cancel button, and the focus goes back where it was. Needs Playwright and
Edge or Chrome; skips when missing.
  python3 tools/test_modals.py"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    import _browser
    _browser.skip_or_fail("playwright is not installed")
import _browser
_browser.quiet_close()
TMP = tempfile.mkdtemp()
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), BZM_NO_BROWSER="1", PYTHONUTF8="1")
os.makedirs(os.path.join(TMP, "data", "הקורסים שלי", "פיזיקה 1"))
os.makedirs(os.environ["LOCALAPPDATA"])
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import live_transcribe as L  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)))
    if not ok:
        fails.append(name)


def launch(p):
    for kw in ({"channel": "msedge"}, {"channel": "chrome"}, {}):
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:
            continue


L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"   # (no model here: the pages are not on the first-run download step)
srv = L.AppServer()
assert srv.start()
url = srv.url.rstrip("/")
L.save_settings(consent_ok=True)

INSIDE = "(id) => { const m = document.getElementById(id); return !!m && m.contains(document.activeElement); }"
with sync_playwright() as p:
    b = launch(p)
    if b is None:
        import _browser
        _browser.skip_or_fail("no browser for Playwright")
    pg = b.new_context(viewport={"width": 1100, "height": 800}, locale="he-IL").new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(url + "/#settings")
    pg.wait_for_timeout(900)
    pg.evaluate("document.querySelectorAll('.modal').forEach(m => m.hidden = true)")
    pg.wait_for_timeout(100)
    # a button on the page opens a dialog (the display and accessibility one, or the confirm one as a fallback)
    opener = pg.evaluate("""() => { const b = document.createElement('button'); b.id = 'testOpener'; b.textContent = 'x';
        document.querySelector('main').appendChild(b); b.focus(); return document.activeElement === b; }""")
    # the confirm dialog, opened the way the app opens it (its buttons are wired when it opens)
    pg.evaluate("() => { window.__r = 'open'; confirmBox('בדיקה', 'טקסט').then(v => { window.__r = v; }); return 1; }")
    pg.wait_for_timeout(150)
    check("a dialog that opens takes the focus", pg.evaluate(INSIDE, "confirm"), pg.evaluate("document.activeElement && document.activeElement.outerHTML.slice(0, 120)"))
    check("the page behind an open dialog cannot be reached (inert)", pg.evaluate("document.querySelector('main').hasAttribute('inert') && document.querySelector('header').hasAttribute('inert')"))
    stayed = True
    for _ in range(12):
        pg.keyboard.press("Tab")
        stayed = stayed and pg.evaluate(INSIDE, "confirm")
    for _ in range(6):
        pg.keyboard.press("Shift+Tab")
        stayed = stayed and pg.evaluate(INSIDE, "confirm")
    check("Tab and Shift+Tab stay inside the dialog", stayed)
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(150)
    check("Escape is the dialog's own cancel button (it closes, and answers 'no')", pg.evaluate("document.getElementById('confirm').hidden") and pg.evaluate("window.__r") is False, pg.evaluate("window.__r"))
    check("...the page can be reached again, and the focus is back where it was",
          not pg.evaluate("document.querySelector('main').hasAttribute('inert')") and opener and pg.evaluate("document.activeElement && document.activeElement.id") == "testOpener",
          pg.evaluate("document.activeElement && document.activeElement.id"))
    # the dialogs whose close button is always wired close with Escape too
    bad = []
    for mid in ("report", "offer", "renCourse", "capModal"):
        pg.evaluate("(id) => { document.querySelectorAll('.modal').forEach(m => m.hidden = true); document.getElementById(id).hidden = false; }", mid)
        pg.wait_for_timeout(300)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(400)
        if not pg.evaluate("(id) => document.getElementById(id).hidden", mid):
            bad.append(mid)
    check("those dialogs close with Escape", not bad, bad)
    # what an older version turned on (an AI app that reads the lectures, the cloud copy) can be turned off in the privacy tab, and only then is it shown (24.12.2026)
    pg.evaluate("openSettings('priv')")
    pg.wait_for_timeout(500)
    clean = pg.evaluate("document.getElementById('oldLinks').hidden")
    sent = []
    pg.route("**/api/cmd", lambda r: (sent.append(r.request.post_data_json), r.fulfill(status=200, content_type="application/json", body='{"ok": true, "status": {}}')))
    pg.evaluate("app.connect = {claude: true}; drawOldLinks({mirror: 'C:\\\\Drive'})")
    n = pg.evaluate("document.querySelectorAll('#oldLinks button').length")
    pg.click("#oldLinks button >> nth=0")
    pg.wait_for_timeout(500)
    check("old connections: hidden when there are none; else a button turns each one off, and the part goes away", clean and n == 2
          and {"action": "disconnect", "app": "claude"} in sent and pg.evaluate("document.getElementById('oldLinks').hidden"), (clean, n, sent))
    check("no script errors", not errors, errors[:3])
    b.close()
srv.stop()
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
