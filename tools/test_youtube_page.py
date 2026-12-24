"""The YouTube screen of the app when one video replaces another, and when the player is not in view.
The bug of 24.12.2026 (new-user test): after a video that its owner does not let play outside YouTube, the next video showed the
first one with its message, no stop button and an empty green line, until the page was loaded again. YouTube is made up here (a
small player that says it is blocked, or plays); the server is real, /api/app and /api/live are changed on the way to the page.
Needs Playwright and Edge or Chrome; skips when missing. YT_SHOTS=<folder> also saves pictures.
  python tools/test_youtube_page.py"""
import json
import os
import re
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
os.environ["BZM_DATA_DIR"] = os.path.join(TMP, "data")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "local")
os.environ["BZM_NO_BROWSER"] = "1"
os.makedirs(os.environ["BZM_DATA_DIR"])
os.makedirs(os.environ["LOCALAPPDATA"])
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import live_transcribe as L  # noqa: E402

fails = []
SHOTS = os.environ.get("YT_SHOTS", "")


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


# the made-up YouTube: "BLOCKED" says error 150 (the owner does not allow it), any other video plays
FAKE_YT = """
window.__made = [];
window.YT = {Player: class {
  constructor(id, o) {
    const old = document.getElementById(id), f = document.createElement("iframe");
    f.id = id; f.srcdoc = "<body style='background:#234;color:#fff;font:40px sans-serif'>" + o.videoId; old.replaceWith(f);
    Object.assign(this, {f, o, st: -1, t0: 0}); window.__made.push(o.videoId);
    setTimeout(() => { o.events.onReady(); if (o.videoId === "BLOCKED") o.events.onError({data: 150}); }, 50);
    if (o.videoId === "BLOCKED") setTimeout(() => o.events.onError({data: 150}), 2500);   // (a late error, after the next video took its place)
  }
  getIframe() { return this.f; }
  playVideo() { if (this.o.videoId !== "BLOCKED") { this.st = 1; this.t0 = Date.now(); } }
  pauseVideo() { this.st = 2; }
  seekTo() {}
  getPlayerState() { return this.st; }
  getPlaybackRate() { return 1; }
  getCurrentTime() { return this.st === 1 ? (Date.now() - this.t0) / 1000 : 0; }
  getDuration() { return 600; }
  getVideoData() { return {title: "סרטון " + this.o.videoId}; }
  destroy() { const d = document.createElement("div"); d.id = this.f.id; this.f.replaceWith(d); }
}};
setTimeout(() => window.onYouTubeIframeAPIReady && window.onYouTubeIframeAPIReady(), 0);
"""


def session(vid, n, **kw):
    return dict({"kind": "live", "lang": "he", "title": "סרטון " + vid, "course": "רשתות", "course_now": "רשתות", "moving": False, "suggest": None,
                 "saved": None, "ready": True, "done": False, "stopping": False, "error": None, "started": 1000.0 + n, "transcript": None,
                 "yt": {"id": vid, "url": "https://www.youtube.com/watch?v=" + vid, "start": 0}, "ready_at": 1000.0 + n, "discard": False,
                 "quick_stop_s": 10, "stopping_for": 0}, **kw)


L.save_settings(consent_ok=True)
L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"
srv = L.AppServer()
assert srv.start()
url = srv.url.rstrip("/")
state = {"session": session("BLOCKED", 1), "next": None, "at": 0}
places = []


def launch(p):
    exe = os.environ.get("HEVANTI_TEST_CHROMIUM")
    for kw in ([{"executable_path": exe}] if exe else []) + [{"channel": "msedge"}, {"channel": "chrome"}, {}]:
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:
            continue
    return None


with sync_playwright() as p:
    b = launch(p)
    if b is None:
        _browser.skip_or_fail("no browser for Playwright")
    ctx = b.new_context(viewport={"width": 1280, "height": 800}, locale="he-IL")
    ctx.route(re.compile(r"^https?://(?!127\.0\.0\.1)"), lambda r: r.fulfill(status=200, content_type="text/javascript", body=FAKE_YT if "iframe_api" in r.request.url else ""))
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("request", lambda r: places.append(json.loads(r.post_data or "{}")) if r.url.endswith("/api/place") else None)
    pg.add_init_script("localStorage.setItem('bzm.consent','1');localStorage.setItem('bzm.tipSet','1')")

    def app_route(route):
        try:
            r = route.fetch()
            d = r.json()
            if state["next"] and time.time() >= state["at"]:   # (the server's answer about the new video comes a little late)
                state["session"], state["next"] = state["next"], None
            d.update(session=state["session"], update=None, key_nag=False, math=dict(d.get("math") or {}, has_key=True, ask=True))
            route.fulfill(response=r, body=json.dumps(d))
        except Exception:
            pass

    def live_route(route):
        route.fulfill(status=200, content_type="application/json", body=json.dumps(
            {"yt": True, "rev": 1, "pending": 0, "lag": 0, "lag_show": 10, "info": {}, "ended": False, "pos": 5, "playing": True, "covered": [], "items": []}))

    def cmd_route(route):
        a = json.loads(route.request.post_data or "{}")
        if a.get("action") == "start_youtube":
            state.update(next=session("GOOD", 2), at=time.time() + 1.5)
        elif a.get("action") not in ("stop",):
            return route.continue_()
        route.fulfill(status=200, content_type="application/json", body='{"ok": true}')

    pg.route("**/api/app*", app_route)
    pg.route("**/api/live*", live_route)
    pg.route("**/api/cmd", cmd_route)
    pg.goto(url + "/")
    pg.wait_for_function("app && app.session", timeout=8000)
    pg.evaluate("location.hash = 'yt'")
    pg.wait_for_function("!document.querySelector('#ytMsg').hidden", timeout=8000)
    check("a video its owner does not allow: the page says so", "לא מאפשר לנגן" in pg.inner_text("#ytMsg"), pg.inner_text("#ytMsg"))
    pg.evaluate("location.hash = ''")
    pg.wait_for_timeout(300)
    pg.evaluate("location.hash = 'yt'")
    pg.wait_for_timeout(600)
    check("...and still says so after going home and back", pg.is_visible("#ytMsg"))

    # another video, as the student does it: home, the link, "open" (the one before it is stopped first)
    pg.evaluate("location.hash = ''")
    state["session"] = dict(state["session"], done=True)
    pg.wait_for_timeout(1500)
    pg.evaluate("startYoutube('https://youtu.be/GOOD', 'he', 'רשתות')")
    try:
        pg.wait_for_function("window.__made[window.__made.length - 1] === 'GOOD'", timeout=8000)
    except Exception:
        pass
    pg.wait_for_timeout(2500)
    look = pg.evaluate("""() => { const v = s => document.querySelector(s).offsetParent !== null;
      return {made: window.__made, msg: v('#ytMsg'), stop: v('#ytStop'), ended: v('#ytEnded'), wait: v('#ytWait'), st: ytPlayer && ytPlayer.getPlayerState(),
              frames: document.querySelectorAll('.ytscreen iframe').length}; }""")
    check("the next video opens in the player, with no reload", look["made"][-1] == "GOOD" and look["frames"] == 1, look)
    check("...without the message of the blocked one", not look["msg"], look)
    check("...with the stop button, and no empty 'saved' line", look["stop"] and not look["ended"], look)
    check("...and it plays", look["st"] == 1 and not look["wait"], look)
    check("the page says which video its report is about", places and places[-1].get("id") == "GOOD", places[-1:])
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        pg.screenshot(path=os.path.join(SHOTS, "yt-next-video.png"))

    # the player scrolled away: it is said, and the report carries what the server needs to take no picture
    note = "כרגע שקפים לא נשמרים"
    check("the whole player is in view: no note", note not in pg.inner_text("#ytAbout"), pg.inner_text("#ytAbout"))
    pg.evaluate("document.body.style.minHeight = '3000px'; window.scrollTo(0, 260)")
    pg.wait_for_timeout(2500)
    check("scrolled to the question: the page says that slides wait for the player", note in pg.inner_text("#ytAbout"), pg.inner_text("#ytAbout"))
    check("...where the student sees it", pg.evaluate("(() => { const r = document.querySelector('#ytAbout').getBoundingClientRect(); return r.top > 60 && r.bottom < innerHeight; })()"))
    v = dict(places[-1]["view"])
    win = (0, 0, int(v["ow"]) or 1280, int(v["oh"]) or 800)
    check("...and no picture is taken then", L.screen_rect(v, wins=[win]) is None, v)
    if SHOTS:
        pg.screenshot(path=os.path.join(SHOTS, "yt-scrolled.png"))
    pg.evaluate("window.scrollTo(0, 0)")
    pg.wait_for_timeout(2500)
    check("back at the player: no note, and a picture can be taken", note not in pg.inner_text("#ytAbout") and L.screen_rect(places[-1]["view"], wins=[win]) is not None, (pg.inner_text("#ytAbout"), places[-1]))

    # the end of the same video
    state["session"] = dict(state["session"], done=True)
    pg.wait_for_function("document.querySelector('#ytEnded').offsetParent !== null", timeout=6000)
    check("the video ended: 'saved', and no stop button", "נשמר" in pg.inner_text("#ytEnded") and pg.is_hidden("#ytStop"), pg.inner_text("#ytEnded"))
    check("no script errors", errs == [], errs)
    b.close()
srv.stop()
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
