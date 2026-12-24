"""The home page shows one of two states: "first" (no Gemini key, or the first-run steps) and "day".
Since 30.11.2026 a lecture that runs or was just saved does not change it: a running one (live or YouTube) only adds
the button "למסך ההרצאה". Checks: the state is picked right, the state changes by
itself without a reload, one solid-green control and no shadow in each state, nothing scrolls sideways at
320 px, the side column goes under the main card below 760 px, and "התחלת הרצאה" only asks for the quick-start window.
The server is real (a made-up library); /api/app and /api/live are changed on the way to the page to play each state.
Needs Playwright and Edge or Chrome; skips when missing. HOME_SHOTS=<folder> also saves a picture of every state
(light and dark, 1280 and 390 px).
  python tools/test_home_modes.py"""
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
os.environ["BZM_DATA_DIR"] = os.path.join(TMP, "data")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "local")
os.environ["BZM_NO_BROWSER"] = "1"
os.makedirs(os.environ["BZM_DATA_DIR"])
os.makedirs(os.environ["LOCALAPPDATA"])
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import live_transcribe as L  # noqa: E402

fails = []
SHOTS = os.environ.get("HOME_SHOTS", "")


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))
    return ok


# a made-up library: two courses, the newest lecture has two marks (★) and a slide
LECS = [("מבוא למדעי המחשב", "2026-11-10 10-00 הרצאה", "2026-11-10 10:00", 0),
        ("מבוא למדעי המחשב", "2026-11-12 10-00 הרצאה", "2026-11-12 10:00", 0),
        ("חדוא 1", "2026-11-11 12-00 הרצאה", "2026-11-11 12:00", 0),
        ("חדוא 1", "2026-11-13 12-00 הרצאה", "2026-11-13 12:00", 2)]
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
    t = time.time() - (len(LECS) - i) * 3600
    os.utime(os.path.join(d, name + ".txt"), (t, t))
NEWEST = "חדוא 1/2026-11-13 12-00 הרצאה"
L.save_settings(consent_ok=True)
L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"   # (no model here: the pages are not on the first-run download step)
srv = L.AppServer()
assert srv.start()
url = srv.url.rstrip("/")

# the states, as the server would say them
NOW = time.time()
LIVE = {"kind": "live", "lang": "he", "title": "", "course": "חדוא 1", "course_now": "חדוא 1", "moving": False, "suggest": None,
        "saved": None, "ready": True, "done": False, "stopping": False, "error": None, "started": NOW - 754, "transcript": None,
        "yt": None, "ready_at": NOW - 750, "discard": False, "quick_stop_s": 10, "stopping_for": 0}
ENDED = dict(LIVE, done=True, saved={"course": "חדוא 1", "minutes": 48, "slides": 12, "f": NEWEST})
KEY = {"has_key": True, "ask": True, "plan": "free"}
NOKEY = {"has_key": False, "ask": False, "plan": "free"}
LIVE_FEED = {"total": 6, "since": 0, "draft": "", "pending": 0, "lag": 0, "fast": False, "shot": None, "info": {}, "ended": False,
             "items": [{"t": NOW - 300, "c": "10:20:00", "x": "נתחיל עם ההגדרה של גבול."},
                       {"t": NOW - 200, "c": "10:21:40", "x": "גבול הוא הערך שהפונקציה מתקרבת אליו."},
                       {"t": NOW - 190, "c": "10:21:50", "x": "[סימון: חשוב]"},
                       {"t": NOW - 100, "c": "10:23:20", "x": "עכשיו נראה למה זה עובד גם מצד שמאל."},
                       {"t": NOW - 60, "c": "10:24:00", "x": "וזה בדיוק המשפט שנשתמש בו בתרגיל."}]}

state = {"math": KEY, "session": None}


def models(he="ready", en="ready", msg="", error=""):
    one = lambda s: {"state": s, "msg": msg if s == "downloading" else "", "error": error if s == "failed" else ""}
    return {"he": one(he), "en": one(en)}


GPU_NONE = {"cards": 0, "libs_ok": True, "state": "", "msg": ""}
GPU_NEEDS = {"cards": 1, "libs_ok": False, "state": "", "msg": ""}
STEPS_JS = """() => {
  const li = id => { const e = document.querySelector(id); return {done: e.classList.contains('done'), off: e.classList.contains('off'), cur: e.getAttribute('aria-current') === 'step', hidden: e.hidden}; };
  const vis = s => { const e = document.querySelector(s); return !!e && e.offsetParent !== null; };
  return {key: li('#stKey'), model: li('#stModel'), gpu: li('#stGpu'), first: li('#stFirst'), num: document.querySelector('#stFirstNum').textContent,
          go: vis('#modelGo') ? document.querySelector('#modelGo').textContent : '', skip: vis('#modelSkip'), prog: vis('#modelProg'),
          pct: document.querySelector('#modelBar').getAttribute('aria-valuenow'), width: document.querySelector('#modelBar > span').style.width,
          stat: document.querySelector('#modelStat').textContent, gpuGo: vis('#gpuStepGo') ? document.querySelector('#gpuStepGo').textContent : '',
          gpuBar: vis('#gpuBar'), pill: document.querySelector('#statePill').textContent};
}"""


def launch(p):
    for kw in ({"channel": "msedge"}, {"channel": "chrome"}, {}):
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:
            continue
    return None


COUNT_JS = """() => {
  const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && (!e.checkVisibility || e.checkVisibility({contentVisibilityAuto: true, visibilityProperty: true})); };
  const probe = document.createElement("i"); probe.style.color = "var(--accent)"; document.body.appendChild(probe);
  const green = getComputedStyle(probe).color; probe.remove();
  const home = document.querySelector("#vHome");
  const all = [...home.querySelectorAll("*")].filter(vis);
  const greens = all.filter(e => getComputedStyle(e).backgroundColor === green && (e.matches("button,a,[role=button],.hresume")));
  const shadows = all.filter(e => !["", "none"].includes(getComputedStyle(e).boxShadow.split(/,(?![^(]*\))/).filter(x => !x.includes("inset")).join()));   // (an inset ring marks a choice; it lifts nothing)
  return {mode: home.dataset.mode, greens: greens.map(e => e.id || e.textContent.trim().slice(0, 30)), shadows: shadows.map(e => e.id || e.className),
          wide: document.documentElement.scrollWidth - document.documentElement.clientWidth};
}"""


with sync_playwright() as p:
    b = launch(p)
    if b is None:
        import _browser
        _browser.skip_or_fail("no browser for Playwright")
    cmds = []

    def page(width=1280, scheme="light"):
        ctx = b.new_context(viewport={"width": width, "height": 900}, locale="he-IL", color_scheme=scheme)
        pg = ctx.new_page()
        pg.add_init_script("localStorage.setItem('bzm.consent','1');localStorage.setItem('bzm.tipSet','1');localStorage.setItem('bzm.noLiveTip','1')")

        def app_route(route):
            try:   # (the whole answer: the page may be closed, or its poll thrown away, at any step - a closing page has nothing to be answered)
                r = route.fetch()
                d = r.json()
                d["math"] = dict(d.get("math") or {}, **state["math"])
                d["session"] = state["session"]
                d["update"] = None
                d["key_nag"] = state.get("key_nag", False)   # (the "a key is a must" dialog: only when a test asks for it)
                for k in ("models", "gpu", "pending", "catchup"):   # (the first-run steps: the Hebrew model and the NVIDIA card, as the server would say them)
                    if k in state:
                        d[k] = state[k]
                if "go" in state:
                    d["go"] = state["go"]
                route.fulfill(response=r, body=json.dumps(d), headers=dict(r.headers, **{"content-type": "application/json"}))
            except Exception:
                pass

        def live_route(route):
            try:
                route.fulfill(status=200, body=json.dumps(LIVE_FEED), headers={"content-type": "application/json"})
            except Exception:
                pass

        def cmd_route(route):
            try:
                body = json.loads(route.request.post_data or "{}")
            except ValueError:
                body = {}
            try:
                if body.get("action") == "key_nag_seen":
                    cmds.append("key_nag_seen")
                    route.fulfill(status=200, body=json.dumps({"ok": True}), headers={"content-type": "application/json"})
                elif body.get("action") in ("quick_new", "toggle_mini", "open_recording"):   # (open_recording: the recording is never really opened here)
                    cmds.append(body.get("action"))
                    route.fulfill(status=200, body=json.dumps({"ok": True, "opened": True}), headers={"content-type": "application/json"})
                elif body.get("action") in ("download_model", "install_gpu", "restart_model"):   # (never a real download or install here)
                    cmds.append(body.get("action") + ":" + str(body.get("lang", "")))
                    out = {"ok": True}
                    if body["action"] == "restart_model":
                        pass
                    elif body["action"] == "download_model":
                        out["models"] = state["models"] = models(he="downloading", msg="מוריד את מודל התמלול: 0%")
                    else:
                        out["gpu"] = state["gpu"] = dict(GPU_NEEDS, state="installing")
                    route.fulfill(status=200, body=json.dumps(out), headers={"content-type": "application/json"})
                else:
                    route.continue_()
            except Exception:   # (the page was closed while the request was on the way)
                pass
        pg.route("**/api/app*", app_route)
        pg.route("**/api/live*", live_route)
        pg.route("**/api/cmd", cmd_route)
        pg.goto(url + "/")
        return ctx, pg

    def wait_mode(pg, mode, ms=6000):
        try:
            pg.wait_for_function("m => document.querySelector('#vHome').dataset.mode === m", arg=mode, timeout=ms)
            return True
        except Exception:
            return False

    def one_green(pg, name):
        pg.mouse.move(0, 0)   # (at rest: a button under the mouse has its hover shadow since 16.12.2026)
        pg.wait_for_timeout(300)
        c = pg.evaluate(COUNT_JS)
        check(name + ": one solid green", len(c["greens"]) == 1, c["greens"])
        check(name + ": no shadow", not c["shadows"], c["shadows"])
        return c

    def shot(pg, name):
        if SHOTS:
            os.makedirs(SHOTS, exist_ok=True)
            pg.wait_for_timeout(300)
            pg.screenshot(path=os.path.join(SHOTS, name + ".png"), full_page=True)

    # --- the states, one page that changes by itself (no reload) ---
    state.update(math=NOKEY, session=None)
    ctx, pg = page()
    check("no key: first time", wait_mode(pg, "first"), pg.evaluate("document.querySelector('#vHome').dataset.mode"))
    one_green(pg, "first")
    check("first: no popup any more", pg.locator("#setupCard").count() == 0)
    check("first: step 2 is grey until step 1 is done", pg.evaluate("document.querySelector('#stFirst').classList.contains('off') && document.querySelector('#stFirst').getAttribute('aria-disabled') === 'true'"))
    check("first: the video is there", pg.locator("#hFirst video[src='/teaser.mp4']").count() == 1)
    state.update(math=dict(NOKEY, plan="paid"))   # (an old page or server may still say "paid": the key is a must since 12.12.2026)
    pg.wait_for_timeout(1500)
    check("an old 'paid AI plan' with no key: still the first time (the key is a must)", wait_mode(pg, "first"))
    check("...and no button for a subscription", pg.locator("#setupPaid").count() == 0 and pg.locator("#planPaid").count() == 0)
    state.update(math=KEY)
    check("with a key: a regular day", wait_mode(pg, "day"))
    # a lecture that runs changes nothing at home but one button to its screen (30.11.2026); a saved one changes nothing
    pg.wait_for_function("document.querySelector('#homeResume') && !document.querySelector('#homeResume').hidden", timeout=6000)
    TEXT_JS = r"document.querySelector('#hDay').innerText.split(/\n+/).map(l => l.trim()).filter(Boolean).join('\n')"   # (the lines, without blank ones)
    day_html = pg.evaluate(TEXT_JS)
    check("day with no lecture: no button to a lecture screen", pg.is_hidden("#goLecture"))
    state.update(math=KEY, session=dict(LIVE))
    pg.wait_for_function("!document.querySelector('#goLecture').hidden", timeout=6000)
    check("a lecture recorded now: home stays a regular day", wait_mode(pg, "day"))
    live_html = "\n".join(l for l in pg.evaluate(TEXT_JS).splitlines() if l != "למסך ההרצאה")
    day_rest = "\n".join(l for l in day_html.splitlines() if l not in ("התחלת הרצאה", "הרצאה מוקלטת או ביוטיוב"))
    check("live: 'התחלת הרצאה' and 'הרצאה מוקלטת או ביוטיוב' are hidden", pg.is_hidden("#startQuick") and pg.is_hidden("#recTile"))
    check("live: the same home, only the button instead of the two start buttons", live_html == day_rest, [l for l in live_html.splitlines() if l not in day_rest.splitlines()] + ["|"] + [l for l in day_rest.splitlines() if l not in live_html.splitlines()])
    check("live: no transcript, marks or slide on the home page", pg.locator("#hLive, #hEnded, #hlNow, #hlMarks, #hlSlide").count() == 0)
    one_green(pg, "live")
    pg.click("#goLecture")
    check("live: the button opens the lecture screen", pg.evaluate("location.hash") == "#live", pg.evaluate("location.hash"))
    pg.evaluate("location.hash = ''")
    wait_mode(pg, "day")
    state.update(session=dict(LIVE, kind="rec", yt={"id": "F1_uOZeYLVE"}))
    pg.wait_for_timeout(2600)
    pg.click("#goLecture")
    check("YouTube transcribed now: the button opens the YouTube screen", pg.evaluate("location.hash") == "#yt", pg.evaluate("location.hash"))
    pg.evaluate("location.hash = ''")
    # a recording: open in the player - nothing at home (no "open in the player" line, no stop); left while it still transcribes - one line (10.12.2026)
    state.update(session=dict(LIVE, kind="rec", title="שיעור 5", detached=False, bg_pct=42))
    pg.wait_for_function("document.querySelector('#goLecture').hidden", timeout=6000)
    pg.wait_for_timeout(2600)
    check("a recording in the player: no line at home about it", pg.is_hidden("#runBanner"))
    state.update(session=dict(LIVE, kind="rec", title="שיעור 5", detached=True, bg_pct=42))
    pg.wait_for_function("!document.querySelector('#runBanner').hidden", timeout=6000)
    check("the player was left while it transcribes: 'מתמלל ברקע: 42%' with the recording's name and a cancel button",
          pg.inner_text("#runWhat") == "מתמלל ברקע: 42%" and pg.inner_text("#runSub") == "שיעור 5" and pg.inner_text("#runStop") == "ביטול"
          and pg.locator("#runBanner button").count() == 1, pg.inner_text("#runBanner"))
    check("...the top bar says it too (not 'הקלטה פתוחה')", pg.inner_text("#statePill") == "מתמלל ברקע", pg.inner_text("#statePill"))
    check("...the two start buttons stay", pg.is_visible("#startQuick") and pg.is_visible("#recTile") and pg.is_hidden("#goLecture"))
    one_green(pg, "background transcription")
    shot(pg, "background-transcription")
    state.update(session=dict(LIVE, kind="rec", title="שיעור 5", detached=True, bg_pct=100))
    pg.wait_for_function("document.querySelector('#runWhat').textContent === 'שומר שקפים ברקע'", timeout=6000)
    state.update(session=dict(ENDED))
    pg.wait_for_function("document.querySelector('#goLecture').hidden", timeout=6000)
    pg.wait_for_function("document.querySelector('#runBanner').hidden", timeout=6000)   # (the line of the recording above: the page has the ended state now)
    check("the lecture ended in this run: home is a regular day", wait_mode(pg, "day"))
    check("ended: the same home as with no lecture", pg.evaluate(TEXT_JS) == day_html)
    check("ended: the two start buttons are back", pg.is_visible("#startQuick") and pg.is_visible("#recTile"))
    # a slow computer kept sound it could not transcribe in time: the top bar says it is being completed now (17.12.2026)
    state["catchup"] = {"left_s": 480, "working": True}
    pg.wait_for_function("document.querySelector('#statePill').textContent.startsWith('משלים תמלול ברקע')", timeout=6000)
    check("kept sound being transcribed after the lecture: the top bar says so, with the minutes of lecture left",
          pg.inner_text("#statePill") == "משלים תמלול ברקע: עוד 8 דק' הרצאה" and "הקול נשמר" in (pg.get_attribute("#statePill", "title") or ""),
          (pg.inner_text("#statePill"), pg.get_attribute("#statePill", "title")))
    check("...and home is the same regular day (no new button)", wait_mode(pg, "day") and pg.evaluate(TEXT_JS) == day_html)
    one_green(pg, "catch-up")
    shot(pg, "catch-up")
    state["catchup"] = {"left_s": 0, "working": False}
    pg.wait_for_function("!document.querySelector('#statePill').textContent.startsWith('משלים')", timeout=6000)
    check("...and when it is done the bar is back, with no hint left on it", not pg.get_attribute("#statePill", "title"), pg.get_attribute("#statePill", "title"))
    one_green(pg, "day")
    check("day: the lecture has marks - the green button is 'לעבור על הסימונים'",
          pg.is_visible("#resGo") and pg.inner_text("#resGo").startswith("לעבור על הסימונים"), pg.evaluate("document.querySelector('#resGo').outerHTML"))
    pg.evaluate("libItems.forEach(x => { x.marks = 0; }); drawHomeDay()")
    check("day: a lecture with no marks - the green button is 'פתיחה'", pg.is_hidden("#resGo") and pg.is_visible("#resOpen") and pg.inner_text("#resOpen") == "פתיחה")
    one_green(pg, "day, a lecture with no marks")
    pg.evaluate("loadLib(true)")
    pg.wait_for_function("document.querySelector('#resGo') && !document.querySelector('#resGo').hidden", timeout=6000)
    check("day: 'continue' is the newest lecture with its marks",
          "חדוא 1" in pg.inner_text("#resTitle") and "2 סימונים" in pg.inner_text("#resSub"), pg.inner_text("#homeResume"))
    check("day: lecture number counted in the course", "הרצאה 2" in pg.inner_text("#resTitle"), pg.inner_text("#resTitle"))
    check("day: two courses", pg.locator("#hCourses li").count() == 2)
    check("day: the last week that has lectures, each with 'פתיחה'", pg.locator("#hRecent button").count() == 4 and all("פתיחה" in x for x in pg.locator("#hRecent button").all_inner_texts()), pg.inner_text("#hRecent"))
    check("day: the lecture to continue is in the week too (its last one)",
          pg.locator("#hRecent button b").last.inner_text() in pg.inner_text("#resTitle"), (pg.inner_text("#hRecent"), pg.inner_text("#resTitle")))
    # 24.12.2026: a course just made was not shown, and while the first lecture ran home said "one lecture" and "no lectures yet" together
    pg.evaluate("""window.__keep = [libItems, courses]; courses = courses.concat({name: 'ביולוגיה של התא', lectures: 0, terms: 0, last: 0}); drawHomeDay()""")
    last = pg.locator("#hCourses li").last.inner_text()
    check("day: a course with no lectures yet is there too, last", pg.locator("#hCourses li").count() == 3 and "ביולוגיה של התא" in last and "אין הרצאות" in last, last)
    shot(pg, "empty-course")
    pg.evaluate("libItems = [Object.assign({}, libItems[0], {running: true})]; courses = [{name: 'רשתות', lectures: 1, terms: 0, last: 5}]; drawHomeDay()")
    check("day: the first lecture still runs: 'one lecture', and not 'no lectures yet'", "הרצאה אחת" in pg.inner_text("#hCourses") and pg.is_hidden("#hEmpty"), pg.inner_text("#hDay"))
    pg.evaluate("libItems = []; courses = [{name: 'רשתות', lectures: 0, terms: 0, last: 0}]; drawHomeDay()")
    check("day: only an empty course: it is shown, and 'no lectures yet' too", pg.is_visible("#hEmpty") and "רשתות" in pg.inner_text("#hCourses"))
    pg.evaluate("[libItems, courses] = window.__keep; drawHomeDay()")
    pg.click("#startQuick")
    pg.wait_for_timeout(400)
    check("day: 'התחלת הרצאה' only asks for the quick-start window", "quick_new" in cmds, cmds)
    pg.click("#resMain")
    pg.wait_for_function("location.hash.startsWith('#t=')", timeout=4000)
    at = pg.evaluate("decodeURIComponent(location.hash)")
    check("day: the name of the lecture opens it at its first mark", at.endswith(NEWEST + "&at=142"), at)
    pg.evaluate("location.hash = ''")
    pg.wait_for_function("!location.hash", timeout=4000)
    pg.click("#resGo")
    pg.wait_for_function("location.hash.startsWith('#t=')", timeout=4000)
    at = pg.evaluate("decodeURIComponent(location.hash)")
    check("day: the green button opens the lecture's marks tab, not the first mark", at.endswith(NEWEST) and "&at=" not in at
          , at)
    try:
        pg.wait_for_function("document.querySelector('#pastTabs [data-pt=marks][aria-selected=true]')", timeout=5000); tab_ok = True
    except Exception:
        tab_ok = False
    check("day: ...and the marks tab is the one that shows", tab_ok)
    pg.evaluate("location.hash = ''")
    # a recording (its file still here, no marks): the green card goes straight back to the player, not to the lecture page (10.12.2026, Roei)
    pg.wait_for_function("!location.hash", timeout=4000)
    pg.wait_for_timeout(800)   # (going home reloads the library: the change below must come after it)
    pg.evaluate("libItems.forEach(x => { if (x.f === %s) { x.kind = 'rec'; x.has_media = true; x.marks = 0; } }); drawHomeDay()" % json.dumps(NEWEST))
    n0 = len(cmds)
    pg.click("#resMain")
    pg.wait_for_timeout(500)
    check("day: a recording opens in the player (open_recording), not the lecture page",
          "open_recording" in cmds[n0:] and not pg.evaluate("location.hash.startsWith('#t=')"), cmds[n0:])
    pg.evaluate("loadLib(true)")
    pg.wait_for_function("document.querySelector('#resGo') && !document.querySelector('#resGo').hidden", timeout=6000)
    pg.click("#recTile")
    check("day: the recording box opens and 'continue' steps aside", pg.is_visible("#recBox") and not pg.is_visible("#homeResume"))
    one_green(pg, "day with the recording box")
    ctx.close()

    # --- the first run, step by step (30.11.2026): the key, the Hebrew model (download on a press), the NVIDIA card when there is one ---
    def steps(pg):
        return pg.evaluate(STEPS_JS)

    def wait_js(pg, js, ms=6000):
        try:
            pg.wait_for_function(js, timeout=ms)
            return True
        except Exception:
            return False

    cmds.clear()
    state.update(math=NOKEY, session=None, models=models(he="missing", en="missing"), gpu=dict(GPU_NONE))
    ctx, pg = page()
    check("setup: no key and no model - the first run, at the key step", wait_mode(pg, "first"))
    s = steps(pg)
    check("setup: step 1 is open, the model step waits (no buttons), no card step without a card",
          s["key"]["cur"] and s["model"]["off"] and not s["model"]["cur"] and s["gpu"]["hidden"] and not s["go"] and s["num"] == "3", s)
    one_green(pg, "setup at the key step")
    state.update(models=models(he="ready", en="missing"))
    check("setup: the model came down before the key was pasted - step 2 is marked done at once, step 1 is still the open one",
          wait_js(pg, "document.querySelector('#stModel').classList.contains('done')") and steps(pg)["key"]["cur"], steps(pg))
    state.update(models=models(he="missing", en="missing"))
    wait_js(pg, "!document.querySelector('#stModel').classList.contains('done')")
    state.update(math=KEY)
    check("setup: the key is there and the model is missing - still the first run, now at the model step",
          wait_js(pg, "document.querySelector('#stModel').getAttribute('aria-current') === 'step'") and pg.evaluate("document.querySelector('#vHome').dataset.mode") == "first")
    s = steps(pg)
    check("setup: step 1 shows as done, step 2 offers 'הורדה' and 'דלגו'", s["key"]["done"] and s["go"] == "הורדה" and s["skip"] and not s["prog"], s)
    check("setup: the top bar no longer says the key is missing", s["pill"] != "חסר מפתח", s["pill"])
    c = one_green(pg, "setup at the model step")
    check("setup: the one green is 'הורדה'", c["greens"] == ["modelGo"], c["greens"])
    pg.wait_for_timeout(1500)
    check("setup: nothing downloads before the press", not any(x.startswith("download_model") for x in cmds), cmds)
    pg.focus("#modelGo")
    pg.keyboard.press("Enter")
    check("setup: 'הורדה' (with the keyboard) asks the server for the Hebrew model only", (pg.wait_for_timeout(600) or True) and "download_model:he" in cmds and not any(x == "download_model:en" for x in cmds), cmds)
    check("setup: while it downloads, the bar shows and 'הורדה' goes away", wait_js(pg, "!document.querySelector('#modelProg').hidden") and not steps(pg)["go"], steps(pg))
    check("setup: the keyboard goes on to 'דלגו' (the pressed button went away)", wait_js(pg, "document.activeElement && document.activeElement.id === 'modelSkip'"), pg.evaluate("document.activeElement && document.activeElement.id"))
    state.update(models=models(he="downloading", en="missing", msg="מוריד את מודל התמלול: 12% (190/1600MB) 9.1MB/s"))
    check("setup: the bar follows /api/app (12%)", wait_js(pg, "document.querySelector('#modelBar').getAttribute('aria-valuenow') === '12'"), steps(pg))
    state.update(models=models(he="downloading", en="missing", msg="מוריד את מודל התמלול: 57% (910/1600MB) 9.4MB/s"))
    check("setup: ...and moves on (57%)", wait_js(pg, "document.querySelector('#modelBar > span').style.width === '57%'"), steps(pg))
    check("setup: the line under the bar says it", "57%" in steps(pg)["stat"], steps(pg)["stat"])
    state.update(models=models(he="failed", en="missing", error="אין חיבור יציב לאינטרנט."))
    check("setup: a failed download says why and offers 'נסו שוב'",
          wait_js(pg, "document.querySelector('#modelGo').textContent === 'נסו שוב' && document.querySelector('#modelGo').offsetParent !== null")
          and "אין חיבור יציב לאינטרנט" in steps(pg)["stat"] and not steps(pg)["prog"], steps(pg))
    one_green(pg, "setup, the download failed")
    state.update(models=models(he="ready", en="missing"))
    check("setup: the model is ready and there is no card - the flow ends: a regular day (the English model is not asked for)", wait_mode(pg, "day"))
    check("setup: the English model was never asked for", not any(x == "download_model:en" for x in cmds), cmds)
    ctx.close()

    # 30.11.2026 (laptop test): after "דלגו" the top bar must not say "מוכן" while the Hebrew model is missing or still coming down
    cmds.clear()
    state.update(math=KEY, session=None, models=models(he="missing", en="missing"), gpu=dict(GPU_NONE))
    ctx, pg = page()
    check("skip: the model step is open", wait_js(pg, "document.querySelector('#stModel').getAttribute('aria-current') === 'step'"))
    pg.click("#modelSkip")
    check("skip: after 'דלגו' the home is a regular day", wait_mode(pg, "day"))
    check("skip: the top bar does not say 'מוכן' with no Hebrew model", wait_js(pg, "document.querySelector('#statePill').textContent.includes('מודל העברית')") and pg.evaluate("document.querySelector('#statePill').textContent") != "מוכן", steps(pg)["pill"])
    state.update(models=models(he="downloading", en="missing", msg="מוריד את מודל העברית: 41% (660/1600MB) 9.4MB/s"))
    check("skip: while it downloads the top bar says so, with the percent", wait_js(pg, "document.querySelector('#statePill').textContent.includes('41%')"), steps(pg)["pill"])
    state.update(models=models(he="failed", en="missing", error="x"))
    check("skip: a failed download is a warning", wait_js(pg, "document.querySelector('#statePill').className.includes('warn')"), steps(pg)["pill"])
    state.update(models=models(he="missing", en="ready"))
    check("skip: a student who works in English only (English model there) gets no warning", wait_js(pg, "document.querySelector('#statePill').textContent === 'מוכן'"), steps(pg)["pill"])
    ctx.close()

    # the line under the bar: a message with no percent (a retry, the regular download) must not say "starting" while the bar has a percent
    cmds.clear()
    state.update(math=KEY, session=None, models=models(he="downloading", en="missing", msg="מוריד את מודל העברית: 33% (530/1600MB) 9.4MB/s"), gpu=dict(GPU_NONE))
    ctx, pg = page()
    check("download line: 33% is shown", wait_js(pg, "document.querySelector('#modelBar').getAttribute('aria-valuenow') === '33'"), steps(pg))
    state.update(models=models(he="downloading", en="missing", msg="מוריד..."))
    pg.wait_for_timeout(1500)
    st = steps(pg)
    check("download line: a message with no percent, with the bar at 33%, is not 'מתחיל'", "מתחיל" not in st["stat"] and "33%" in st["stat"], st["stat"])
    check("download line: no restart button right after the start", pg.evaluate("document.querySelector('#modelRestart').hidden"))
    pg.evaluate("modelSigAt = Date.now() - 61000; drawSetup()")
    check("download line: after a minute with no progress the restart button shows", not pg.evaluate("document.querySelector('#modelRestart').hidden"))
    pg.click("#modelRestart")
    check("download line: it asks the server to restart the Hebrew model", (pg.wait_for_timeout(500) or True) and "restart_model:he" in cmds, cmds)
    ctx.close()

    # the NVIDIA card: step 3, only with a card Hevanti cannot use yet
    cmds.clear()
    state.update(math=KEY, models=models(he="ready", en="missing"), gpu=dict(GPU_NEEDS))
    ctx, pg = page()
    check("setup: a card that needs the install - the first run, at step 3", wait_mode(pg, "first") and wait_js(pg, "document.querySelector('#stGpu').getAttribute('aria-current') === 'step'"))
    s = steps(pg)
    check("setup: step 3 shows, the model step is done, the last line is number 4, the card's bar above home is not shown too",
          not s["gpu"]["hidden"] and s["model"]["done"] and s["num"] == "4" and s["gpuGo"] == "התקנה" and not s["gpuBar"], s)
    c = one_green(pg, "setup at the card step")
    check("setup: the one green is 'התקנה'", c["greens"] == ["gpuStepGo"], c["greens"])
    pg.click("#gpuStepGo")
    check("setup: 'התקנה' runs the existing install", (pg.wait_for_timeout(600) or True) and "install_gpu:" in cmds, cmds)
    check("setup: while it installs, 'התקנה' goes away and the line says so", wait_js(pg, "document.querySelector('#gpuStepGo').offsetParent === null") and "מתקין" in pg.inner_text("#gpuStepStat"))
    for scheme in ("light", "dark"):
        pg.emulate_media(color_scheme=scheme)
        pg.set_viewport_size({"width": 320, "height": 900})
        pg.wait_for_timeout(300)
        c = pg.evaluate(COUNT_JS)
        check(f"setup at the card step, 320px {scheme}: no sideways scroll", c["wide"] <= 0, c["wide"])
    pg.set_viewport_size({"width": 1280, "height": 900})
    pg.click("#gpuSkip")
    check("setup: 'דלגו' on the card - a regular day", wait_mode(pg, "day"))
    ctx.close()
    state.update(gpu=dict(GPU_NONE))

    # the NVIDIA strip (a regular day): one low strip under the two lecture buttons; its X hides it for this run only
    STRIP_JS = """() => { const q = s => document.querySelector(s), vis = e => !!e && !e.hidden && e.offsetParent !== null;
      const b = q('#gpuBar'), r = b.getBoundingClientRect(), acts = q('#hDay .hhacts').getBoundingClientRect(), x = q('#gpuX');
      const kids = [...b.children].filter(vis).map(e => e.getBoundingClientRect());
      const ls = Object.keys(localStorage).concat(Object.keys(sessionStorage)).filter(k => /gpu|nvidia/i.test(k));
      return {shown: vis(b), under: r.top >= acts.bottom - 1, left: r.left, right: r.right, vw: innerWidth, over: document.documentElement.scrollWidth - innerWidth,
              inside: kids.every(k => k.left >= r.left - 1 && k.right <= r.right + 1), title: q('#gpuTitle').textContent, go: q('#gpuGo').textContent,
              xName: x.getAttribute('aria-label'), xShown: vis(x), stored: ls}; }"""
    cmds.clear()
    state.update(math=KEY, models=models(he="ready", en="ready"), gpu=dict(GPU_NEEDS))
    ctx, pg = page()
    wait_mode(pg, "first"); pg.click("#gpuSkip")   # (the card is offered as step 3 first; the strip is what a skipped step leaves on a regular day)
    check("strip: a regular day with a card that needs the install shows the strip", wait_mode(pg, "day") and wait_js(pg, "!document.querySelector('#gpuBar').hidden"))
    st = pg.evaluate(STRIP_JS)
    check("strip: under the lecture buttons, with the title, the unchanged button text and a close button named 'סגירה'",
          st["shown"] and st["under"] and st["title"] == "זיהינו כרטיס מסך של NVIDIA" and st["go"] == "להתקין עכשיו" and st["xShown"] and st["xName"] == "סגירה", st)
    for w in (1280, 1200, 1000, 800, 390, 320):
        for scheme in ("light", "dark"):
            pg.emulate_media(color_scheme=scheme)
            pg.set_viewport_size({"width": w, "height": 900})
            pg.wait_for_timeout(150)
            st = pg.evaluate(STRIP_JS)
            check(f"strip, {w}px {scheme}: inside the window, nothing scrolls sideways", st["shown"] and st["over"] <= 0 and st["left"] >= 0 and st["right"] <= st["vw"] and st["inside"], st)
            if SHOTS and scheme == "dark" and w in (1280, 390):
                shot(pg, f"nvidia-strip-{scheme}-{w}")
    pg.emulate_media(color_scheme="light")
    pg.set_viewport_size({"width": 1280, "height": 900})
    pg.click("#gpuX")
    check("strip: the X hides it", wait_js(pg, "document.querySelector('#gpuBar').hidden"))
    pg.wait_for_timeout(2500)   # (the page asks the server again: it stays closed in this run of the page)
    check("strip: ...and it stays hidden while the page polls", pg.evaluate("document.querySelector('#gpuBar').hidden"))
    check("strip: nothing is saved about the close (not in the settings, not in the browser)", pg.evaluate(STRIP_JS.replace("const b = q('#gpuBar'), r = b.getBoundingClientRect(), acts = q('#hDay .hhacts').getBoundingClientRect(), x = q('#gpuX');", "const b = q('#gpuBar'), r = {top: 0, left: 0, right: 0}, acts = {bottom: 0}, x = q('#gpuX');").replace("title: q('#gpuTitle').textContent, ", "title: '', "))["stored"] == [] and "gpu" not in json.dumps(L.load_settings()).lower())
    ctx.close()
    ctx, pg = page()   # (a new window, as on the next start of Hevanti)
    wait_mode(pg, "first"); pg.click("#gpuSkip")
    check("strip: opening again brings it back", wait_mode(pg, "day") and wait_js(pg, "!document.querySelector('#gpuBar').hidden"))
    ctx.close()
    state.update(gpu=dict(GPU_NONE))
    ctx, pg = page()
    check("strip: no card to install, no strip", wait_mode(pg, "day") and pg.evaluate("document.querySelector('#gpuBar').hidden"))
    ctx.close()
    for k in ("models", "gpu"):
        state.pop(k, None)

    # "דלגו" on the model: for this run only (nothing saved); a card that is done ends the step
    state.update(math=KEY, models=models(he="missing", en="missing"))
    ctx, pg = page()
    wait_mode(pg, "first")
    for scheme in ("light", "dark"):
        pg.emulate_media(color_scheme=scheme)
        pg.set_viewport_size({"width": 320, "height": 900})
        pg.wait_for_timeout(300)
        c = pg.evaluate(COUNT_JS)
        check(f"setup at the model step, 320px {scheme}: no sideways scroll", c["wide"] <= 0, c["wide"])
        if SHOTS:
            shot(pg, f"setup-model-{scheme}-320")
    pg.set_viewport_size({"width": 1280, "height": 900})
    pg.emulate_media(color_scheme="light")
    pg.click("#modelSkip")
    check("setup: 'דלגו' on the model - a regular day", wait_mode(pg, "day"))
    pg.reload()
    check("setup: ...and it stays skipped when the page reloads in the same run", wait_mode(pg, "day") and not pg.evaluate("document.querySelector('#vHome').dataset.mode === 'first'"))
    ctx.close()
    ctx, pg = page()   # (a new window, as on the next start of Hevanti: nothing was saved)
    check("setup: the next start offers the model again (the skip was not saved)", wait_mode(pg, "first"))
    before = json.dumps(L.load_settings(), sort_keys=True)
    ctx.close()
    check("setup: the settings hold nothing about the skip", "skip" not in before.lower(), before[:200])
    state.update(math=dict(NOKEY, plan="paid"), models=models(he="missing", en="missing"))
    ctx, pg = page()
    check("setup: an old 'paid AI plan' with no key starts at the key step", wait_mode(pg, "first") and wait_js(pg, "!document.querySelector('#stKey').classList.contains('done') && document.querySelector('#stKey').getAttribute('aria-current') === 'step'"), steps(pg))
    ctx.close()
    state.update(math=KEY, models=models(he="ready", en="missing"))
    ctx, pg = page()
    check("setup: only the English model is missing - a regular day (English downloads when an English lecture is asked for)", wait_mode(pg, "day"))
    ctx.close()
    for k in ("models", "gpu"):
        state.pop(k, None)

    # --- "הדבקת מפתח" in the floating window while the app is open: the open window goes to the settings (no second window) ---
    state.update(math=KEY, session=None)
    state.pop("go", None)
    ctx, pg = page()
    wait_mode(pg, "day")
    pg.wait_for_timeout(1500)
    check("go: nothing asked, the page stays at home", pg.evaluate("location.hash") in ("", "#"), pg.evaluate("location.hash"))
    state["go"] = {"view": "settings", "n": 5}
    pg.wait_for_function("location.hash === '#settings'", timeout=6000)
    check("go: the server asks for the settings, the open window shows them", pg.is_visible("#vSettings"))
    pg.evaluate("location.hash = ''")
    pg.wait_for_timeout(2500)
    check("go: the same request is not played again", pg.evaluate("location.hash") in ("", "#"), pg.evaluate("location.hash"))
    ctx.close()
    state["go"] = {"view": "settings", "n": 5}
    ctx, pg = page()   # (a page that opens after the request: it only remembers it)
    wait_mode(pg, "day")
    pg.wait_for_timeout(2000)
    check("go: an old request is not replayed by a window that opens later", pg.evaluate("location.hash") in ("", "#"), pg.evaluate("location.hash"))
    ctx.close()
    state["go"] = {"view": "live", "n": 3}
    ctx, pg = page()
    wait_mode(pg, "day")
    pg.wait_for_timeout(1500)
    state["go"] = {"view": "live", "n": 4}
    pg.wait_for_function("location.hash === '#live'", timeout=6000)
    check("go: 'לאפליקציה' from the floating window (a live lecture): the open window shows the lecture screen", pg.is_visible("#vLive"))
    pg.evaluate("location.hash = ''")
    pg.wait_for_timeout(500)
    state["go"] = {"view": "yt", "n": 5}
    pg.wait_for_function("location.hash === '#yt'", timeout=6000)
    check("go: ...and the YouTube screen for a video", pg.is_visible("#vYt"))
    pg.evaluate("location.hash = ''")   # (leave the YouTube screen before closing: its player keeps asking things)
    pg.wait_for_timeout(800)
    ctx.close()
    state["go"] = {"view": "rec", "n": 7}
    ctx, pg = page()
    wait_mode(pg, "day")
    pg.wait_for_timeout(1500)
    state["go"] = {"view": "rec", "n": 8}
    pg.wait_for_function("location.hash === '#rec'", timeout=6000)
    pg.wait_for_function("!document.querySelector('#recBox').hidden", timeout=4000)
    check("go: 'open the app' from the quick-start window (a recording): the open window shows the recording box", pg.is_visible("#recBox"))
    pg.click("#recClose")
    state["go"] = {"view": "rec", "n": 9}
    pg.wait_for_function("!document.querySelector('#recBox').hidden", timeout=6000)
    check("go: ...also when the page is already at #rec with the box closed", pg.is_visible("#recBox"))
    pg.evaluate("location.hash = 'settings'")
    pg.wait_for_function("document.querySelector('#vSettings') && !document.querySelector('#vSettings').hidden", timeout=4000)
    state["go"] = {"view": "home", "n": 10}
    pg.wait_for_function("location.hash === '' || location.hash === '#'", timeout=6000)
    check("go: 'open the app' without a view: the open window goes home", pg.is_visible("#vHome") and not pg.is_visible("#vSettings"))
    ctx.close()
    state.pop("go", None)

    # --- the app opened straight on the live screen ("to the app" mid-lecture, real run 30.11.2026): "קורס:" shows the lecture's course ---
    state.update(math=KEY, session=dict(LIVE))
    ctx, pg = page()
    pg.goto(url + "/?open=1#live")
    try:
        pg.wait_for_function("document.querySelector('#liveCourse') && document.querySelector('#liveCourse').value === 'חדוא 1'", timeout=8000)
    except Exception:
        pass
    check("live screen opened directly: the course list holds the courses and shows the lecture's course",
          pg.evaluate("document.querySelector('#liveCourse').value") == "חדוא 1" and pg.evaluate("document.querySelector('#liveCourse').options.length") >= 2,
          pg.evaluate("[document.querySelector('#liveCourse').value, document.querySelector('#liveCourse').options.length]"))
    ctx.close()
    state.update(session=None)

    # --- a recording sent from Panopto (/send): the language question has one solid green, Hebrew (real run 30.11.2026: there were two) ---
    state.update(session=None, pending={"source": "https://x.panopto.eu/v.m3u8", "name": "הרצאה", "title": "הרצאה", "via": "link"})
    ctx, pg = page()
    pg.wait_for_selector("#offer:not([hidden])", timeout=8000)
    greens = pg.evaluate("[...document.querySelectorAll('#offer button')].filter(b => getComputedStyle(b).backgroundColor === getComputedStyle(document.querySelector('#offer [data-offer=he]')).backgroundColor).map(b => b.textContent)")
    check("the Panopto language question: one solid green (עברית)", greens == ["עברית"], greens)
    ctx.close()
    # the bookmark sends only the address: the heading is a short name, the full address once below it (10.12.2026: the address showed twice)
    raw = "https://x.cloud.panopto.eu/Panopto/Pages/Viewer.aspx?id=bbbb-1111"
    state.update(pending={"source": raw, "name": raw, "title": "", "via": "link"})
    ctx, pg = page()
    pg.wait_for_selector("#offer:not([hidden])", timeout=8000)
    head, via = pg.inner_text("#offName"), pg.inner_text("#offVia")
    check("a Panopto link with no name: the heading says 'הקלטה מפנופטו' and its site, not the address", "הקלטה מפנופטו" in head and "x.cloud.panopto.eu" in head and "Viewer.aspx" not in head, head)
    check("...and the full address shows once, below it", raw in via, via)
    ctx.close()
    state.pop("pending", None)


    # --- no key: once in each launch, a dialog says the key is a must (12.12.2026) ---
    NAG_JS = """() => { const m = document.querySelector('#keyNag'); return {open: !m.hidden, focus: document.activeElement && document.activeElement.id,
        inert: document.querySelector('main').hasAttribute('inert'), wide: document.documentElement.scrollWidth - document.documentElement.clientWidth,
        greens: (() => { const i = document.createElement('i'); i.style.color = 'var(--accent)'; document.body.appendChild(i); const g = getComputedStyle(i).color; i.remove();
            return [...m.querySelectorAll('button')].filter(b => getComputedStyle(b).backgroundColor === g).map(b => b.id); })()}; }"""
    state.update(math=NOKEY, session=None, key_nag=False)
    ctx, pg = page()
    wait_mode(pg, "first")
    pg.wait_for_timeout(1200)
    check("no key, a page opened by hand (no key_nag): no dialog", pg.is_hidden("#keyNag"))
    ctx.close()
    state.update(key_nag=True)
    del cmds[:]
    for scheme in ("light", "dark"):
        for w in (1280, 320):
            ctx, pg = page(w, scheme)
            ok = wait_js(pg, "!document.querySelector('#keyNag').hidden")
            pg.wait_for_timeout(300)
            n = pg.evaluate(NAG_JS)
            check(f"key dialog {scheme} {w}px: open, the focus on 'לחיבור התשובות', the page behind it inert", ok and n["focus"] == "keyNagGo" and n["inert"], n)
            check(f"key dialog {scheme} {w}px: one solid green, no sideways scroll", n["greens"] == ["keyNagGo"] and n["wide"] <= 0, n)
            if SHOTS:
                shot(pg, f"keynag-{scheme}-{w}")
            ctx.close()
    check("key dialog: the page tells the server it was shown (once in this launch)", "key_nag_seen" in cmds, cmds)
    ctx, pg = page()
    wait_js(pg, "!document.querySelector('#keyNag').hidden")
    pg.keyboard.press("Tab")
    check("key dialog: Tab stays inside it", pg.evaluate("document.activeElement.closest('#keyNag') !== null"), pg.evaluate("document.activeElement.id"))
    pg.keyboard.press("Escape")
    check("key dialog: Escape closes it", wait_js(pg, "document.querySelector('#keyNag').hidden") and not pg.evaluate("document.querySelector('main').hasAttribute('inert')"))
    pg.wait_for_timeout(1500)
    check("key dialog: once closed, it does not come back in the same page", pg.is_hidden("#keyNag"))
    ctx.close()
    ctx, pg = page()
    wait_js(pg, "!document.querySelector('#keyNag').hidden")
    pg.click("#keyNagGo")
    check("key dialog: 'לחיבור התשובות' opens the key tab of the settings, the cursor in the key box",
          wait_js(pg, "location.hash === '#settings' && !document.querySelector('#set-key').hidden && document.querySelector('#keyNag').hidden")
          and wait_js(pg, "document.activeElement && document.activeElement.id === 'mathKey'"), pg.evaluate("[location.hash, document.activeElement && document.activeElement.id]"))
    ctx.close()
    state.update(math=KEY)
    ctx, pg = page()
    wait_mode(pg, "day")
    pg.wait_for_timeout(1200)
    check("key dialog: with a key, never (even if the server still says key_nag)", pg.is_hidden("#keyNag"))
    ctx.close()
    state.update(key_nag=False)

    # --- the side column under the main card below 760 px; no sideways scroll at 320 ---
    for name, mode, st in (("first", "first", {"math": NOKEY, "session": None}), ("live", "day", {"math": KEY, "session": dict(LIVE)}),
                           ("ended", "day", {"math": KEY, "session": dict(ENDED, started=NOW - 1)}), ("day", "day", {"math": KEY, "session": None})):
        state.update(st)
        for w in (320, 700):
            ctx, pg = page(w)
            wait_mode(pg, mode)
            pg.wait_for_timeout(600)
            c = pg.evaluate(COUNT_JS)
            check(f"{name} at {w}px: no sideways scroll", c["wide"] <= 0, c["wide"])
            if mode != "day":
                under = pg.evaluate(f"(() => {{ const s = document.querySelector('#h{mode[0].upper() + mode[1:]} .hside'), m = document.querySelector('#h{mode[0].upper() + mode[1:]} .hmain'); return s.getBoundingClientRect().top >= m.getBoundingClientRect().bottom - 1; }})()")
                check(f"{mode} at {w}px: the side column is under the main card", under)
            ctx.close()
        if SHOTS:
            for scheme in ("light", "dark"):
                for w in (1280, 390):
                    ctx, pg = page(w, scheme)
                    wait_mode(pg, mode)
                    shot(pg, f"{name}-{scheme}-{w}")
                    ctx.close()

    # --- the two outline buttons at home ("התחלת הרצאה", "הרצאה מוקלטת או ביוטיוב"): hover fills soft green, keyboard focus shows a thick ring ---
    state.update(math=KEY, session=None)
    for scheme in ("light", "dark"):
        ctx, pg = page(1280, scheme)
        if not check(f"home, {scheme}: the regular day is shown (the two outline buttons are there)", wait_mode(pg, "day", 15000),
                     pg.evaluate("document.querySelector('#vHome').dataset.mode")):
            ctx.close()
            continue   # (on a busy computer the first answer of /api/app can come late; waiting 15 s is enough, a crash 30 s later said nothing)
        pg.wait_for_timeout(500)
        soft = pg.evaluate("(() => { const d = document.createElement('i'); d.style.background = 'var(--accent-soft)'; document.body.appendChild(d); const c = getComputedStyle(d).backgroundColor; d.remove(); return c; })()")
        for sel, nm in (("#startQuick", "start"), ("#recTile", "recorded")):
            idle = pg.evaluate(f"getComputedStyle(document.querySelector('{sel}')).backgroundColor")
            check(f"home {nm} button, {scheme}: idle fill is transparent", idle in ("rgba(0, 0, 0, 0)", "transparent"), idle)
            pg.hover(sel)
            pg.wait_for_timeout(350)
            hov = pg.evaluate(f"getComputedStyle(document.querySelector('{sel}')).backgroundColor")
            check(f"home {nm} button, {scheme}: hover fills soft green", hov == soft, (hov, soft))
            pg.mouse.move(5, 5)
            pg.focus("body")
            pg.evaluate(f"document.querySelector('{sel}').focus()")
            pg.keyboard.press("Shift+Tab")
            pg.keyboard.press("Tab")
            pg.wait_for_timeout(350)
            f = pg.evaluate(f"(() => {{ const e = document.querySelector('{sel}'), c = getComputedStyle(e); return {{on: document.activeElement === e, w: c.outlineWidth, st: c.outlineStyle, bg: c.backgroundColor}}; }})()")
            check(f"home {nm} button, {scheme}: keyboard focus shows a 3 px ring and the fill", f["on"] and f["w"] == "3px" and f["st"] == "solid" and f["bg"] == soft, f)
        if SHOTS:
            pg.hover("#startQuick")
            shot(pg, f"day-hover-{scheme}")
        ctx.close()

    # --- accessibility settings: large text, high contrast, no motion: still one green, no sideways scroll ---
    state.update(math=KEY, session=dict(LIVE))
    ctx, pg = page(390)
    pg.add_init_script("localStorage.setItem('bzm.a11y', JSON.stringify({zoom: 1, tx: 1.4, contrast: true, still: true}))")
    pg.reload()
    wait_mode(pg, "day")
    pg.wait_for_function("!document.querySelector('#goLecture').hidden", timeout=6000)
    pg.wait_for_timeout(600)
    c = pg.evaluate(COUNT_JS)
    check("live with large text and high contrast: no sideways scroll", c["wide"] <= 0, c["wide"])
    check("no motion: the recording dot is still", pg.evaluate("getComputedStyle(document.querySelector('#goLecture .hrecdot')).animationName") in ("none", ""))
    ctx.close()
    b.close()
srv.stop() if hasattr(srv, "stop") else None
print("all passed" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
