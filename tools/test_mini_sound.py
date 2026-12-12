"""The floating window says when the speakers are muted or at 0% (laptop test 12.12.2026: six minutes of silence, nothing said): the line
comes from /api/live info.sound_warn, goes when it is gone, and fits at 320 px. Needs Playwright and Edge or Chrome; skips when missing.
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
state = {"warn": MSG}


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
            {"total": 0, "items": [], "lag": 0, "info": {"sound_warn": state["warn"]}})))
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
        state["warn"] = MSG
        check(f"{scheme}: no page errors", not errs, errs)
    b.close()

srv.stop() if hasattr(srv, "stop") else None
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
