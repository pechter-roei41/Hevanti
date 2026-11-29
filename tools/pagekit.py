"""Shared by test_api_smoke.py, test_pages_console.py and test_visual.py (not a test itself): a made-up library with fixed data,
a real server on a temporary folder (no key, no network), a browser, and the list of screens.
"""
import datetime
import json
import os
import sys
import tempfile
import time
from urllib.parse import parse_qs, urlsplit

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROGRAM = os.path.join(HERE, "System", "Program")
FIXED_ISO = "2026-11-17T12:00:00"    # a fixed "now" for everything the pages draw from the clock (the browser's clock is set to it too)
FIXED_NOW = datetime.datetime(2026, 11, 17, 12, tzinfo=datetime.timezone.utc).timestamp()
NEWEST = "חדוא 1/2026-11-13 12-00 הרצאה"
COURSE = "חדוא 1"

LECS = [("מבוא למדעי המחשב", "2026-11-10 10-00 הרצאה", "2026-11-10 10:00", 0),
        ("מבוא למדעי המחשב", "2026-11-12 10-00 הרצאה", "2026-11-12 10:00", 0),
        (COURSE, "2026-11-11 12-00 הרצאה", "2026-11-11 12:00", 0),
        (COURSE, "2026-11-13 12-00 הרצאה", "2026-11-13 12:00", 2)]


def boot(app=True):
    """Temporary data and local folders, the made-up library, and the imported program. Returns the module."""
    tmp = tempfile.mkdtemp()
    os.environ.update(BZM_DATA_DIR=os.path.join(tmp, "data"), LOCALAPPDATA=os.path.join(tmp, "local"), BZM_NO_BROWSER="1",
                      PYTHONUTF8="1", TZ="UTC")
    os.makedirs(os.environ["BZM_DATA_DIR"])
    os.makedirs(os.environ["LOCALAPPDATA"])
    sys.path.insert(0, PROGRAM)
    import live_transcribe as L
    for i, (c, name, when, marks) in enumerate(LECS):
        d = os.path.join(L.LIB_DIR, c, name)
        os.makedirs(os.path.join(d, "שקופיות"), exist_ok=True)
        rows = [f"# תמלול הרצאה (עברית) - התחלה {when}",
                "[10:01:00 | +0:01:00] היום נדבר על נגזרות של פונקציות מורכבות.",
                "[10:02:00 | +0:02:00] כלל השרשרת אומר שגוזרים את החיצונית ואז כופלים בפנימית."]
        if marks:
            rows += ["[10:02:30 | +0:02:30] [סימון: חשוב]", "[10:03:00 | +0:03:00] בואו נראה דוגמה עם סינוס.",
                     "[10:04:00 | +0:04:00] [סימון: חשוב]"]
        with open(os.path.join(d, name + ".txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(rows) + "\n")
        t = FIXED_NOW - (len(LECS) - i) * 86400
        os.utime(os.path.join(d, name + ".txt"), (t, t))
    L.save_settings(consent_ok=True)
    return L


KEY = {"has_key": True, "ask": True, "plan": "free"}
NOKEY = {"has_key": False, "ask": False, "plan": "free"}
LIVE = {"kind": "live", "lang": "he", "title": "", "course": COURSE, "course_now": COURSE, "moving": False, "suggest": None,
        "saved": None, "ready": True, "done": False, "stopping": False, "error": None, "started": FIXED_NOW - 754, "transcript": None,
        "yt": None, "ready_at": FIXED_NOW - 750, "discard": False, "quick_stop_s": 10, "stopping_for": 0}
ENDED = dict(LIVE, done=True, saved={"course": COURSE, "minutes": 48, "slides": 12, "f": NEWEST})
LIVE_FEED = {"total": 4, "since": 0, "draft": "", "pending": 0, "lag": 0, "fast": False, "shot": None, "info": {}, "ended": False,
             "items": [{"t": FIXED_NOW - 300, "c": "10:20:00", "x": "נתחיל עם ההגדרה של גבול."},
                       {"t": FIXED_NOW - 200, "c": "10:21:40", "x": "גבול הוא הערך שהפונקציה מתקרבת אליו."},
                       {"t": FIXED_NOW - 190, "c": "10:21:50", "x": "[סימון: חשוב]"},
                       {"t": FIXED_NOW - 100, "c": "10:23:20", "x": "עכשיו נראה למה זה עובד גם מצד שמאל."}]}

# every screen: (name, how to get to it). "home:<state>" states are played by changing /api/app and /api/live on the way to the page.
SETTINGS_TABS = ["key", "tune", "cap", "a11y", "ai", "priv"]
SCREENS = ([("home-first", "home", "first"), ("home-live", "home", "live"), ("home-ended", "home", "ended"), ("home-day", "home", "day"),
            ("courses", "#courses", None), ("course", "#c=" + COURSE, None), ("lecture", "#t=" + NEWEST, None), ("how", "#how", None)]
           + [("settings-" + t, "#settings", t) for t in SETTINGS_TABS]
           + [("mini", "/mini", None), ("quick", "/quick", None), ("player", "/player", None)])


def launch(p):
    exe = os.environ.get("HEVANTI_TEST_CHROMIUM")
    if exe:
        return p.chromium.launch(headless=True, executable_path=exe, args=["--no-sandbox"])
    for kw in ({}, {"channel": "msedge"}, {"channel": "chrome"}):
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:
            continue
    return None


def new_page(browser, base_url, width, scheme, home_state=None, frozen=True, external="block"):
    """A page with the made-up state of the app. Returns (context, page, log) where log collects errors."""
    ctx = browser.new_context(viewport={"width": width, "height": 900 if width > 600 else 844}, locale="he-IL", color_scheme=scheme,
                              reduced_motion="reduce", timezone_id="UTC", service_workers="block")
    pg = ctx.new_page()
    log = {"errors": [], "failed": []}
    if frozen:
        pg.clock.set_fixed_time(FIXED_ISO + "Z")
    pg.add_init_script("localStorage.setItem('bzm.consent','1');localStorage.setItem('bzm.tipSet','1');localStorage.setItem('bzm.noLiveTip','1');"
                       "localStorage.setItem('bzm.lecTip','1')")
    mode = {"first": (NOKEY, None), "live": (KEY, LIVE), "ended": (KEY, ENDED), "day": (KEY, None)}.get(home_state or "day")

    def app_route(route):
        try:
            r = route.fetch()
            d = r.json()
            d["math"] = dict(d.get("math") or {}, **mode[0])
            d["session"] = mode[1]
            d["update"] = None
            route.fulfill(response=r, body=json.dumps(d), headers=dict(r.headers, **{"content-type": "application/json"}))
        except Exception:
            pass

    def live_route(route):
        try:
            since = int((parse_qs(urlsplit(route.request.url).query).get("since") or ["0"])[0])   # (like the real one: only what is new)
            feed = LIVE_FEED if mode[1] is not None else dict(LIVE_FEED, items=[], total=0)
            if since >= feed["total"]:
                feed = dict(feed, items=[], since=since)
            route.fulfill(status=200, body=json.dumps(feed), headers={"content-type": "application/json"})
        except Exception:
            pass

    def other_sites(route):
        try:
            if external == "block":
                route.abort()
            else:
                route.continue_()
        except Exception:
            pass
    pg.route("**/api/app*", app_route)
    pg.route("**/api/live*", live_route)
    pg.route(lambda u: not u.startswith(base_url) and not u.startswith("data:") and not u.startswith("blob:"), other_sites)
    own = base_url.rstrip("/")

    def on_console(m):
        if m.type == "error" and "net::ERR_FAILED" not in m.text and "Failed to load resource" not in m.text:
            log["errors"].append("console: " + m.text[:200])

    def on_failed(r):
        if r.url.startswith(own):
            log["failed"].append(f"{r.method} {r.url[len(own):][:90]} {r.failure}")

    def on_response(r):
        if r.url.startswith(own) and r.status >= 400:
            log["failed"].append(f"{r.request.method} {r.url[len(own):][:90]} -> {r.status}")
    pg.on("console", on_console)
    pg.on("pageerror", lambda e: log["errors"].append("pageerror: " + str(e)[:200]))
    pg.on("requestfailed", on_failed)
    pg.on("response", on_response)
    return ctx, pg, log


def open_screen(pg, base_url, screen):
    """Go to a screen and let it settle."""
    name, where, extra = screen
    base = base_url.rstrip("/")
    if where == "home":
        pg.goto(base + "/")
        try:
            pg.wait_for_function("m => document.querySelector('#vHome') && document.querySelector('#vHome').dataset.mode === m", arg=extra, timeout=6000)
        except Exception:
            pass
    elif where.startswith("#"):
        pg.goto(base + "/")
        pg.wait_for_selector("#vHome", state="attached")
        pg.evaluate("h => { location.hash = h; }", where[1:])
        if extra:
            pg.wait_for_selector("#settab-" + extra, state="attached", timeout=6000)
            pg.evaluate("t => document.querySelector('#settab-' + t).click()", extra)
    else:
        pg.goto(base + where)
    try:
        pg.wait_for_load_state("networkidle", timeout=4000)
    except Exception:
        pass
    pg.wait_for_timeout(500)
