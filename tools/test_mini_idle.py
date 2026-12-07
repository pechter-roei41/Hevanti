"""The floating window with no lecture running (29.11.2026): the title row says "אין הרצאה פעילה" with a grey dot and the ★ off, "מה פספסתי" and
the ask box are not shown, a quiet note sits in the middle, a solid green "התחלת הרצאה" is the only solid control, "מעבר על ההרצאה האחרונה" shows
under it only when a lecture exists (it opens that lecture in the app, then the window steps aside), the buttons sit at the bottom, and
"התחלת הרצאה" asks for the quick-start window with `if_closed` (nothing else happens when it is open already). Against made-up answers of the server.
Needs Playwright and Edge or Chrome; skips when missing.
  python3 tools/test_mini_idle.py"""
import json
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
os.environ["BZM_DATA_DIR"] = os.path.join(TMP, "data")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "local")
os.environ["BZM_NO_BROWSER"] = "1"
os.makedirs(os.environ["BZM_DATA_DIR"])
os.makedirs(os.environ["LOCALAPPDATA"])
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import live_transcribe as L  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)))
    if not ok:
        fails.append(name)


L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"   # (no model here: the pages are not on the first-run download step)
srv = L.AppServer()
assert srv.start()
url = srv.url.rstrip("/")


def launch(p):
    for kw in ({"channel": "msedge"}, {"channel": "chrome"}, {}):
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:
            continue
    return None


def page_for(b, session, library):
    pg = b.new_context(viewport={"width": 380, "height": 460}, locale="he-IL").new_page()
    pg.errs, pg.cmds = [], []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.route("**/api/app*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(
        {"session": session, "math": {"ask": True}, "ai_apps": {}, "connect": {}, "has_key": True})))
    pg.route("**/api/library*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"items": library, "courses": []})))
    pg.route("**/api/live*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"total": 0, "items": [], "lag": 0, "info": {}})))
    pg.route("**/api/cmd", lambda r: (pg.cmds.append(json.loads(r.request.post_data or "{}")), r.fulfill(status=200, content_type="application/json", body='{"ok":true}'))[1])
    pg.goto(url + "/mini")
    pg.wait_for_timeout(1500)
    return pg


LAST = [{"f": "פיזיקה/הרצאה 3", "course": "פיזיקה", "title": "הרצאה 3", "mtime": 2}, {"f": "פיזיקה/הרצאה 2", "course": "פיזיקה", "title": "הרצאה 2", "mtime": 1}]
VIS = "s => { const e = document.querySelector(s); return !!(e && e.offsetParent); }"

with sync_playwright() as p:
    b = launch(p)
    if b is None:
        import _browser
        _browser.skip_or_fail("no browser for Playwright")

    pg = page_for(b, None, LAST)
    check("the title row says there is no active lecture", pg.inner_text("#lec").strip() == "אין הרצאה פעילה", pg.inner_text("#lec"))
    check("the dot is grey (the recording red is only for a lecture)", not pg.evaluate("document.body.classList.contains('on')"))
    check("the star and the menu are in the row", pg.evaluate(VIS, "#markImp") and pg.evaluate(VIS, "#menuBtn"))
    check("'מה פספסתי' and the ask box are not shown", not pg.evaluate(VIS, "#miss") and not pg.evaluate(VIS, "#box"))
    check("the green 'התחלת הרצאה' is shown", pg.evaluate(VIS, "#idleStart") and pg.inner_text("#idleStart").strip() == "התחלת הרצאה")
    check("the last lecture's button is shown, named for the lecture", pg.evaluate(VIS, "#idleLast") and "הרצאה 3" in (pg.get_attribute("#idleLast", "aria-label") or ""))
    check("only one solid green control", pg.evaluate("[...document.querySelectorAll('button')].filter(b => b.offsetParent && getComputedStyle(b).backgroundColor === getComputedStyle(document.querySelector('#idleStart')).backgroundColor).length") == 1)
    check("the quiet note in the middle says no lecture is running", pg.evaluate(VIS, ".idleMid") and "אין הרצאה פעילה כרגע" in pg.inner_text(".idleMid"))
    check("the star is off (disabled, an outline)", pg.evaluate("document.querySelector('#markImp').disabled") and pg.evaluate("getComputedStyle(document.querySelector('#markImp svg')).fill") == "none")
    check("the buttons sit at the bottom: the last lecture's under the start button, near the bottom edge",
          pg.evaluate("document.querySelector('#idleLast').getBoundingClientRect().top > document.querySelector('#idleStart').getBoundingClientRect().bottom && innerHeight - document.querySelector('#idleLast').getBoundingClientRect().bottom < 24"))
    check("the window keeps its usual height (no request to resize it)", not [c for c in pg.cmds if c.get("action") == "mini_fit"], pg.cmds)
    pg.cmds.clear()
    pg.click("#idleLast")
    pg.wait_for_timeout(300)
    check("the last lecture opens in the app (the newest one) and the window steps aside",
          {"action": "open_lecture", "f": "פיזיקה/הרצאה 3"} in pg.cmds and any(c.get("action") == "hide_mini" for c in pg.cmds), pg.cmds)
    pg.cmds.clear()
    pg.click("#idleStart")
    pg.wait_for_timeout(300)
    check("'התחלת הרצאה' asks for the quick-start window, only if it is not open already", {"action": "quick_new", "if_closed": True} in pg.cmds, pg.cmds)
    check("no script errors", not pg.errs, pg.errs)

    pg = page_for(b, None, [])
    check("no lecture ever: the start button only, nothing about a last lecture", pg.evaluate(VIS, "#idleStart") and not pg.evaluate(VIS, "#idleLast") and not pg.evaluate(VIS, "#box"))
    check("no lecture ever: the start button is the lowest, at the bottom edge", pg.evaluate("innerHeight - document.querySelector('#idleStart').getBoundingClientRect().bottom < 24"))
    pg.set_viewport_size({"width": 320, "height": 260})
    pg.wait_for_timeout(200)
    check("a short, narrow window: no sideways scroll and the start button still in view",
          pg.evaluate("document.documentElement.scrollWidth <= innerWidth && document.querySelector('#idleStart').getBoundingClientRect().bottom <= innerHeight"))

    pg = page_for(b, {"kind": "live", "done": False, "course": "פיזיקה", "started": 1, "ready": True}, LAST)
    check("a live lecture: the window is the usual one (no idle block, 'מה פספסתי' and the box)",
          not pg.evaluate(VIS, "#idle") and pg.evaluate(VIS, "#miss") and pg.evaluate(VIS, "#box"))
    check("a live lecture: the red dot shows", "הרצאה חיה" in pg.inner_text("#lec") and pg.evaluate("document.body.classList.contains('on')"))
    check("a live lecture: the star is on again", not pg.evaluate("document.querySelector('#markImp').disabled"))
    b.close()

print("\nall passed" if not fails else "\nFAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
