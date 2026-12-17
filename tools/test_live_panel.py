"""The live lecture screen (12.12.2026): the transcript takes the whole width by default; one button opens the side panel
(the question to the AI, the last screenshot) and closes it again; the choice is saved in the settings (live_panel), so
the next lecture (another page, another browser) opens the same way. One solid green either way: the button while the
panel is closed, "תשובה כאן" while it is open. Keyboard, focus ring, aria-expanded, 320 px light and dark with large
text, and the paused-screenshots line when the panel is closed. Needs Playwright and Edge or Chrome; skips when missing.
  python3 tools/test_live_panel.py"""
import json
import os
import sys
import tempfile
import time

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
os.makedirs(os.environ["BZM_DATA_DIR"])
os.makedirs(os.environ["LOCALAPPDATA"])
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import live_transcribe as L  # noqa: E402

fails = []



def saved_panel(want, limit=5.0):
    """live_panel as saved in the settings, once it is `want` or after `limit` seconds: the page saves it in the background
    (a fixed 300-600 ms wait failed on a slow CI runner, 17.12.2026, while the next page already opened it as saved)."""
    end = time.time() + limit
    while True:
        v = L.load_settings().get("live_panel")
        if v is want or time.time() > end:
            return v
        time.sleep(0.1)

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


L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"
srv = L.AppServer()
assert srv.start()
url = srv.url.rstrip("/")
L.save_settings(consent_ok=True, math={"key": L.keep_secret("AQ.fake"), "ask": True})
LIVE = [{"i": i, "t": i * 5, "c": "00:%02d:00" % i, "x": "שורה מספר %d בתמלול של ההרצאה" % i} for i in range(8)]
state = {"paused": False}
OPEN_TXT, CLOSE_TXT = "שאלה ל‑AI וצילום מסך", "הסתרת השאלה והצילום"


def open_live(b, width=1280, theme="light"):
    pg = b.new_context(viewport={"width": width, "height": 860}, locale="he-IL", color_scheme=theme).new_page()
    pg.errs = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)))

    def app(route):
        resp = route.fetch()
        d = resp.json()   # (live_panel comes from the real server: what was saved)
        d["session"] = {"kind": "live", "lang": "he", "title": "", "course": "פיזיקה", "ready": True, "done": False, "stopping": False, "started": 0, "yt": False}
        d["math"] = dict(d.get("math") or {}, has_key=True, ask=True, on=True)
        d["capture"] = dict(d.get("capture") or {}, paused=state["paused"])
        route.fulfill(response=resp, body=json.dumps(d))
    pg.route("**/api/app*", app)
    pg.route("**/api/live*", lambda r: r.fulfill(content_type="application/json", body=json.dumps(
        {"total": len(LIVE), "since": 0, "draft": "", "pending": 0, "lag": 0, "fast": False, "shot": None, "info": {}, "ended": False, "items": LIVE, "marks": state.get("marks", [])})))
    pg.goto(url + "/#live")
    pg.wait_for_selector("#liveAsk .ais button", state="attached", timeout=10000)
    pg.wait_for_timeout(700)
    pg.evaluate("document.querySelectorAll('.modal').forEach(m => m.hidden = true)")
    return pg


SOLID = """() => { const p = document.createElement('button'); p.className = 'btn'; document.body.appendChild(p); const green = getComputedStyle(p).backgroundColor; p.remove();
    return [...document.querySelectorAll('#vLive button, #vLive a.btn')].filter(b => b.offsetParent !== null && getComputedStyle(b).backgroundColor === green).map(b => b.textContent.trim()); }"""
VIS = "(s) => { const e = document.querySelector(s); return !!e && e.offsetParent !== null && e.getBoundingClientRect().width > 0; }"

with sync_playwright() as p:
    b = launch(p)
    if b is None:
        _browser.skip_or_fail("no browser for Playwright")
    # ---- 1. closed by default ----
    pg = open_live(b)
    btn = "#livePanelBtn"
    check("default: the button is there, named, and says the panel is closed", pg.is_visible(btn) and pg.inner_text(btn).strip() == OPEN_TXT and pg.get_attribute(btn, "aria-expanded") == "false"
          and pg.get_attribute(btn, "aria-controls") == "liveSide", [pg.inner_text(btn), pg.get_attribute(btn, "aria-expanded")])
    check("default: the question box and the last screenshot are hidden", not pg.evaluate(VIS, "#liveAsk") and not pg.evaluate(VIS, ".shotbox"))
    w = pg.evaluate("() => [document.querySelector('#vLive .tbox').getBoundingClientRect().width, document.querySelector('#liveSplit').getBoundingClientRect().width]")
    check("default: the transcript takes the whole width", abs(w[0] - w[1]) < 2, w)
    check("default: one solid green on the screen, and it is this button", pg.evaluate(SOLID) == [OPEN_TXT], pg.evaluate(SOLID))
    # ---- 2. open with the keyboard ----
    pg.focus("#liveFind")
    pg.keyboard.press("Tab")
    ring = pg.evaluate("() => { const e = document.activeElement, s = getComputedStyle(e); return [e.id, s.outlineStyle, s.outlineWidth]; }")
    check("keyboard: Tab from the search reaches the button, with a 2px solid focus ring", ring == ["livePanelBtn", "solid", "2px"], ring)
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(300)
    check("open: aria-expanded is true and the button says it hides them", pg.get_attribute(btn, "aria-expanded") == "true" and pg.inner_text(btn).strip() == CLOSE_TXT)
    check("open: the question box and the last screenshot show", pg.evaluate(VIS, "#liveAsk") and pg.evaluate(VIS, ".shotbox"))
    w = pg.evaluate("() => [document.querySelector('#vLive .tbox').getBoundingClientRect().width, document.querySelector('#liveSplit').getBoundingClientRect().width]")
    check("open: the transcript narrows (today's layout: transcript + side panel)", w[0] < w[1] * 0.75, w)
    check("open: one solid green, and it is 'תשובה כאן'", pg.evaluate(SOLID) == ["תשובה כאן"], pg.evaluate(SOLID))
    check("open: the focus stays on the button", pg.evaluate("document.activeElement.id") == "livePanelBtn")
    pg.wait_for_timeout(300)
    check("open: saved in the settings", saved_panel(True) is True, L.load_settings().get("live_panel"))
    check("no script errors (1)", pg.errs == [], pg.errs)
    pg.context.close()
    # ---- 3. remembered: a new page (the next lecture) opens it, and closing is remembered too ----
    pg = open_live(b)
    check("remembered: a new page opens with the panel open", pg.get_attribute(btn, "aria-expanded") == "true" and pg.evaluate(VIS, "#liveAsk"))
    pg.click(btn)
    pg.wait_for_timeout(400)
    check("the same button closes it", pg.get_attribute(btn, "aria-expanded") == "false" and not pg.evaluate(VIS, "#liveAsk"))
    check("closed: saved in the settings", saved_panel(False) is False, L.load_settings().get("live_panel"))
    pg.context.close()
    pg = open_live(b)
    check("remembered: the next page is closed again", pg.get_attribute(btn, "aria-expanded") == "false" and not pg.evaluate(VIS, "#liveAsk"))
    # ---- 4. paused screenshots: closed, a line above the transcript says so ----
    state["paused"] = True
    pg.evaluate("capSig = ''; poll()")
    pg.wait_for_timeout(1500)
    check("closed + screenshots paused: a line says so, with 'המשך הצילום'", pg.is_visible("#livePaused") and "מושהה" in pg.inner_text("#livePaused") and pg.is_visible("#livePaused button"))
    pg.click(btn)
    pg.wait_for_timeout(300)
    check("open + paused: the line goes (the panel's own card shows it)", not pg.is_visible("#livePaused"))
    pg.click(btn)
    state["paused"] = False
    pg.evaluate("capSig = ''; poll()")
    pg.wait_for_timeout(1500)
    check("not paused: no line", not pg.is_visible("#livePaused"))
    check("no script errors (2)", pg.errs == [], pg.errs)
    pg.context.close()
    # ---- 4b. a ★ just pressed shows at once at the end of the transcript, and goes when the server no longer has it waiting ----
    # (16.12.2026: its line is written only after what was said before it is transcribed, so the band came half a minute late)
    state["marks"] = ["00:09:00"]
    pg = open_live(b)
    pg.wait_for_timeout(1500)
    wait = pg.evaluate("() => [...document.querySelectorAll('#liveLines li.markwait')].map(li => [li.textContent, li === li.parentElement.lastElementChild])")
    check("★ waiting: one row at the end of the transcript, with its time and '★ סומן'", len(wait) == 1 and "★ סומן" in wait[0][0] and "00:09:00" in wait[0][0] and wait[0][1], wait)
    band = pg.evaluate("() => { const li = document.querySelector('#liveLines li.markwait'), m = document.createElement('li'); m.className = 'mark'; li.parentElement.appendChild(m); const r = [getComputedStyle(li).backgroundColor, getComputedStyle(m).backgroundColor]; m.remove(); return r; }")
    check("★ waiting: it has the band of a mark (yellow is only for marks)", band[0] == band[1], band)
    pg.wait_for_timeout(1200)
    check("★ waiting: drawn once, not added again on every poll", pg.evaluate("document.querySelectorAll('#liveLines li.markwait').length") == 1)
    state["marks"] = []
    pg.wait_for_timeout(1500)
    check("★ written: the waiting row goes", pg.evaluate("document.querySelectorAll('#liveLines li.markwait').length") == 0)
    check("no script errors (★)", pg.errs == [], pg.errs)
    pg.context.close()
    # ---- 5. 320 px, light and dark, large text and no motion: nothing scrolls sideways, open or closed ----
    L.save_settings(a11y_view={"tx": 2.0, "read": True}, a11y_still=True)
    for theme in ("light", "dark"):
        for on in (False, True):
            L.save_settings(live_panel=on)
            pg = open_live(b, 320, theme)
            sw = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(f"320px, {theme}, large text, panel {'open' if on else 'closed'}: no sideways scroll", sw <= 0, f"{sw}px")
            check(f"320px, {theme}: the button is at least 24px high", pg.evaluate(f"document.querySelector('{btn}').getBoundingClientRect().height") >= 24)
            pg.context.close()
    b.close()
srv.stop()
print()
print("all passed" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
