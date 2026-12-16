"""The floating window says when the speakers are muted or at 0% (laptop test 12.12.2026: six minutes of silence, nothing said): the line
comes from /api/live info.sound_warn, goes when it is gone, and fits at 320 px. The very quiet sound too (13.12.2026, info.quiet_warn),
with an X that sends quiet_dismiss; and both lines on the live lecture screen of the app. Needs Playwright and Edge or Chrome; skips when missing.
With SHOTS=<folder> it saves a picture of the window, light and dark.
  python3 tools/test_mini_sound.py"""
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


L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"
srv = L.AppServer()
assert srv.start()
url = srv.url.rstrip("/")
MSG = L.silenced_notice({"silenced_since": 0.0}, True, 100.0)
state = {"warn": MSG, "quiet": None}
L.save_settings(consent_ok=True, math={"key": L.keep_secret("AQ.fake"), "ask": True})


def info():
    return {"sound_warn": state["warn"], "quiet_warn": state["quiet"], "idle_ask": state.get("idle")}


def cmds_of(pg):
    """Record the commands a page sends (and answer them, so nothing reaches the real server)."""
    sent = []

    def h(r):
        try:
            sent.append(json.loads(r.request.post_data or "{}"))
        except ValueError:
            pass
        r.fulfill(status=200, content_type="application/json", body='{"ok": true}')
    pg.route("**/api/cmd*", h)
    return sent


def launch(p):
    for kw in ({"channel": "msedge"}, {"channel": "chrome"}, {}):
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:
            continue
    return None


with sync_playwright() as p:
    b = launch(p)
    if b is None:
        _browser.skip_or_fail("no browser for Playwright")
    for scheme in ("light", "dark"):
        pg = b.new_context(viewport={"width": 380, "height": 560}, locale="he-IL", color_scheme=scheme).new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("**/api/app*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(
            {"session": {"kind": "live", "done": False, "course": "פיזיקה"}, "math": {"ask": True}, "ai_apps": {}, "connect": {}, "has_key": True})))
        pg.route("**/api/live*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(
            {"total": 0, "items": [], "lag": 0, "info": info()})))
        pg.goto(url + "/mini")
        pg.wait_for_selector("#sndWarn:not([hidden])", timeout=10000)
        check(f"{scheme}: the muted speakers are said in the floating window", pg.text_content("#sndWarn") == MSG, pg.text_content("#sndWarn"))
        check(f"{scheme}: it is an alert (a screen reader says it)", pg.get_attribute("#sndWarn", "role") == "alert")
        if os.environ.get("SHOTS"):
            pg.screenshot(path=os.path.join(os.environ["SHOTS"], f"mini-muted-{scheme}.png"))
        pg.set_viewport_size({"width": 320, "height": 560})
        check(f"{scheme}: at 320 px no sideways scroll", pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
        state["warn"] = None
        pg.wait_for_selector("#sndWarn[hidden]", state="attached", timeout=10000)
        check(f"{scheme}: the sound is back: the line goes", pg.is_hidden("#sndWarn"))
        # the very quiet sound (13.12.2026): its own line, with an X that hides it until the end of the lecture
        sent = cmds_of(pg)
        state["warn"], state["quiet"] = None, L.QUIET_NOTICE
        pg.wait_for_selector("#quietWarn:not([hidden])", timeout=10000)
        check(f"{scheme}: the quiet sound is said in the floating window", pg.text_content("#quietText") == L.QUIET_NOTICE, pg.text_content("#quietText"))
        check(f"{scheme}: it is an alert, and its X has a name", pg.get_attribute("#quietText", "role") == "alert" and "סוף ההרצאה" in (pg.get_attribute("#quietX", "aria-label") or ""))
        box = pg.eval_on_selector("#quietX", "e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; }")
        check(f"{scheme}: the X is at least 24 px", box[0] >= 24 and box[1] >= 24, box)
        check(f"{scheme}: the quiet line at 320 px: no sideways scroll", pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
        if os.environ.get("SHOTS"):
            pg.set_viewport_size({"width": 380, "height": 560})
            pg.screenshot(path=os.path.join(os.environ["SHOTS"], f"mini-quiet-{scheme}.png"))
        state["warn"] = MSG
        pg.wait_for_selector("#sndWarn:not([hidden])", timeout=10000)
        check(f"{scheme}: muted and quiet together: only the muted line (it says more)", pg.is_hidden("#quietWarn"))
        state["warn"] = None
        pg.wait_for_selector("#quietWarn:not([hidden])", timeout=10000)
        pg.click("#quietX")
        pg.wait_for_timeout(300)
        check(f"{scheme}: the X hides it and tells Hevanti (quiet_dismiss)", pg.is_hidden("#quietWarn") and {"action": "quiet_dismiss"} in sent, sent)
        state["quiet"] = None
        pg.wait_for_timeout(1500)
        check(f"{scheme}: the volume is up: nothing shows", pg.is_hidden("#quietWarn") and pg.is_hidden("#sndWarn"))
        # nothing new for a quarter of an hour (16.12.2026): the floating window asks whether to stop, and only asks
        state["idle"] = L.IDLE_NOTICE
        pg.wait_for_selector("#idleAsk:not([hidden])", timeout=10000)
        check(f"{scheme}: idle: the question shows, with 'stop and save' and 'keep recording'", pg.text_content("#idleText") == L.IDLE_NOTICE
              and pg.text_content("#idleStop") == "לעצור ולשמור" and pg.text_content("#idleGo") == "להמשיך להקליט" and pg.get_attribute("#idleAsk", "role") == "alertdialog")
        check(f"{scheme}: idle: nothing was stopped by itself", not any(x.get("action") == "stop" for x in sent), sent)
        check(f"{scheme}: idle: at 320 px no sideways scroll", pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
        pg.click("#idleGo")
        pg.wait_for_timeout(300)
        check(f"{scheme}: idle: 'keep recording' hides it and tells Hevanti (idle_continue)", pg.is_hidden("#idleAsk") and {"action": "idle_continue"} in sent, sent)
        pg.wait_for_selector("#idleAsk:not([hidden])", timeout=10000)
        pg.click("#idleStop")
        pg.wait_for_timeout(300)
        check(f"{scheme}: idle: 'stop and save' stops and keeps the lecture", {"action": "stop", "discard": False} in sent, sent)
        state["idle"] = None
        state["warn"] = MSG
        check(f"{scheme}: no page errors", not errs, errs)

    # the live lecture screen of the app shows the same lines, above the transcript
    LIVE = [{"i": i, "t": i * 5, "c": "00:%02d:00" % i, "x": "שורה מספר %d בתמלול" % i} for i in range(4)]
    for scheme in ("light", "dark"):
        pg = b.new_context(viewport={"width": 1280, "height": 800}, locale="he-IL", color_scheme=scheme).new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))

        def app(route):
            resp = route.fetch()
            d = resp.json()
            d["session"] = {"kind": "live", "lang": "he", "title": "", "course": "פיזיקה", "ready": True, "done": False, "stopping": False, "started": 0, "yt": False}
            d["math"] = dict(d.get("math") or {}, has_key=True, ask=True, on=True)
            route.fulfill(response=resp, body=json.dumps(d))
        pg.route("**/api/app*", app)
        pg.route("**/api/live*", lambda r: r.fulfill(content_type="application/json", body=json.dumps(
            {"total": len(LIVE), "since": 0, "draft": "", "pending": 0, "lag": 0, "fast": False, "shot": None, "info": info(), "ended": False, "items": LIVE})))
        sent = cmds_of(pg)
        state["warn"], state["quiet"] = MSG, None
        pg.goto(url + "/#live")
        pg.wait_for_selector("#liveSnd:not([hidden])", timeout=10000)
        pg.wait_for_timeout(700)
        pg.evaluate("document.querySelectorAll('.modal').forEach(m => m.hidden = true)")
        check(f"app {scheme}: the muted speakers on the live screen, with no X", pg.text_content("#liveSndText") == MSG and pg.is_hidden("#liveSndX"))
        state["warn"], state["quiet"] = None, L.QUIET_NOTICE
        pg.wait_for_function("document.querySelector('#liveSndText').textContent.includes('שקט מאוד')", timeout=10000)
        check(f"app {scheme}: the quiet sound on the live screen, with its close button", pg.is_visible("#liveSndX"))
        top = pg.evaluate("[document.querySelector('#liveSnd').getBoundingClientRect().bottom, document.querySelector('#liveLines').getBoundingClientRect().top]")
        check(f"app {scheme}: the line is above the transcript", top[0] <= top[1] + 1, top)
        if os.environ.get("SHOTS"):
            pg.screenshot(path=os.path.join(os.environ["SHOTS"], f"app-live-quiet-{scheme}.png"))
        pg.set_viewport_size({"width": 320, "height": 800})
        pg.wait_for_timeout(300)
        check(f"app {scheme}: at 320 px no sideways scroll", pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
        pg.evaluate("document.querySelectorAll('.modal').forEach(m => m.hidden = true)")   # (the live screen's tip may open after a moment)
        pg.click("#liveSndX")
        pg.wait_for_timeout(300)
        check(f"app {scheme}: the close button hides it and tells Hevanti", pg.is_hidden("#liveSnd") and {"action": "quiet_dismiss"} in sent, sent)
        state["quiet"] = None
        pg.wait_for_timeout(1500)
        check(f"app {scheme}: the volume is up: nothing shows", pg.is_hidden("#liveSnd"))
        state["idle"] = L.IDLE_NOTICE
        pg.wait_for_selector("#liveIdle:not([hidden])", timeout=10000)
        check(f"app {scheme}: idle: the live screen asks too", pg.text_content("#liveIdleText") == L.IDLE_NOTICE and pg.is_visible("#liveIdleStop") and pg.is_visible("#liveIdleGo"))
        check(f"app {scheme}: idle: at 320 px no sideways scroll", pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
        pg.click("#liveIdleGo")
        pg.wait_for_timeout(300)
        check(f"app {scheme}: idle: 'keep recording' tells Hevanti", pg.is_hidden("#liveIdle") and {"action": "idle_continue"} in sent, sent)
        pg.wait_for_selector("#liveIdle:not([hidden])", timeout=10000)
        pg.click("#liveIdleStop")
        pg.wait_for_timeout(300)
        check(f"app {scheme}: idle: 'stop and save' stops, with no second question", {"action": "stop"} in sent and pg.is_hidden("#confirmBox") if pg.query_selector("#confirmBox") else {"action": "stop"} in sent, sent)
        state["idle"] = None
        check(f"app {scheme}: no page errors", not errs, errs)
    b.close()

srv.stop() if hasattr(srv, "stop") else None
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
