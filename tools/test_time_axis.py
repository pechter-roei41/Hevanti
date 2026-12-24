"""The time-axis look (DESIGN.md, "The Time Axis").
Checks: the times of the slides and marks in /api/library; the same ground on every screen; the week at home (this week; while
it is empty, the last week with lectures; Friday only when it has one); the axis with the mouse (the hour and the slide's picture, a star,
a question, a press) and with the keyboard; the ledger by course; nothing scrolls sideways at 320 px; no script errors.
The server is real, with a made-up library. Needs Playwright and Edge or Chrome; skips when missing.
  python tools/test_time_axis.py"""
import io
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
from PIL import Image  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:500]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def hms(t):
    return f"{t // 3600}:{t // 60 % 60:02}:{t % 60:02}"


def lecture(course, name, when, length, slides=(), marks=(), qa=(), age=0):
    """A live lecture that started at `when`: a line every 5 minutes, slides and marks at these seconds."""
    d = os.path.join(L.LIB_DIR, course, name)
    os.makedirs(os.path.join(d, L.SLIDES_NAME))
    h, m = int(when[11:13]), int(when[14:16])

    def clock(t):
        t += h * 3600 + m * 60
        return f"{t // 3600:02}:{t // 60 % 60:02}:{t % 60:02}"
    ev = [(t, 0, f"נאמר בדקה {t // 60}.") for t in range(0, length + 1, 300)]
    for t in slides:
        fn = clock(t).replace(":", "-") + ".jpg"
        buf = io.BytesIO()
        Image.new("RGB", (320, 180), (40, 60, 110)).save(buf, "JPEG")
        open(os.path.join(d, L.SLIDES_NAME, fn), "wb").write(buf.getvalue())
        ev.append((t, 1, f"[צילום מסך: {L.SLIDES_NAME}/{fn}]"))
    ev += [(t, 2, "[סימון: חשוב]") for t in marks]
    path = os.path.join(d, name + ".txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# תמלול הרצאה (עברית) - התחלה {when}\n" + "".join(f"[{clock(t)} | +{hms(t)}] {x}\n" for t, _, x in sorted(ev)) + "# סוף\n")
    if qa:
        with open(os.path.join(d, L.QA_NAME), "w", encoding="utf-8") as f:
            f.write("# שאלות ותשובות\n\n" + "".join(f"## 13.12 12:00 · {clock(t)}\n**שאלה:** {q}\n\nתשובה.\n\n" for t, q in qa))
    ts = time.time() - age * 3600
    os.utime(path, (ts, ts))


# the week of Sunday 13.12.2026 to Thursday 17.12.2026, one lecture before it, and one on a Friday
lecture("אלגברה", "מטריצות", "2026-12-16 10:00", 3600, slides=(300, 1200, 2400), marks=(1500,), qa=((2700, "מה זו מטריצה הפיכה?"),), age=1)
lecture("אלגברה", "וקטורים", "2026-12-13 10:00", 1800, slides=(60,), age=2)
lecture("פיזיקה", "תנועה", "2026-12-14 12:00", 2700, age=3)
lecture("פיזיקה", "כוחות", "2026-12-04 09:00", 2700, marks=(600, 900), age=4)
MATR = "אלגברה/מטריצות"

lib = {e["f"]: e for e in L.library()}
check("library: the times of the slides and the marks", lib[MATR]["slides_at"] == [300, 1200, 2400] and lib[MATR]["marks_at"] == [1500], lib[MATR])
with open(os.path.join(L.LIB_DIR, "פיזיקה", "תנועה", L.MARKS_NAME), "w", encoding="utf-8") as f:   # (the marks of a recording live beside the transcript)
    json.dump({"marks": [{"t": 900.5, "kind": "חשוב"}, {"t": 30, "kind": "חשוב"}]}, f, ensure_ascii=False)
a = {e["f"]: e for e in L.library()}["פיזיקה/תנועה"]
b_ = {e["f"]: e for e in L.library()}["פיזיקה/תנועה"]
check("library: a recording's own marks are there too, in order, and are not added again on the next read (the cached entry stays clean)",
      a["marks_at"] == [30, 900.5] == b_["marks_at"] and b_["marks"] == 2, (a["marks_at"], b_["marks_at"], b_["marks"]))

L.save_settings(consent_ok=True)
L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"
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


WEEK = """() => ({name: document.querySelector('#hWeekName').textContent, days: [...document.querySelectorAll('#hRecent > li')].map(li => ({
  day: li.querySelector('h3').textContent, today: li.getAttribute('aria-current') === 'date', slots: [...li.querySelectorAll('.slot b')].map(x => x.textContent)}))})"""

with sync_playwright() as p:
    b = launch(p)
    if b is None:
        _browser.skip_or_fail("no browser for Playwright")

    def page(width=1280, height=900, now="2026-12-16T13:00:00", scheme="light", hash_=""):
        ctx = b.new_context(viewport={"width": width, "height": height}, locale="he-IL", color_scheme=scheme, reduced_motion="reduce")
        pg = ctx.new_page()
        pg.errs = []
        pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        pg.clock.set_fixed_time(now)
        pg.add_init_script("localStorage.setItem('bzm.consent','1');localStorage.setItem('bzm.tipSet','1')")

        def app_route(route):
            try:
                r = route.fetch()
                d = r.json()
                d["math"] = dict(d.get("math") or {}, has_key=True, ask=True, plan="free")
                d["update"] = None
                route.fulfill(response=r, body=json.dumps(d))
            except Exception:
                pass
        pg.route("**/api/app*", app_route)
        pg.goto(url + "/" + hash_)
        return pg

    def home(**kw):
        pg = page(**kw)
        pg.wait_for_function("document.querySelectorAll('#hRecent .slot').length > 0", timeout=8000)
        return pg

    def tip(pg):
        return pg.evaluate("(h => { const t = document.querySelector(h + ' .axtip'); return t.hidden ? null : {text: t.innerText, img: !!t.querySelector('img')}; })", AX)

    # ---- the week ----
    pg = home()
    w = pg.evaluate(WEEK)
    check("week: this week, Sunday to Thursday, no Friday without a lecture", w["name"] == "השבוע" and len(w["days"]) == 5 and w["days"][0]["day"] == "יום ראשון 13.12", w)
    check("week: each lecture on its own day, today is marked", [len(d["slots"]) for d in w["days"]] == [1, 1, 0, 1, 0] and [d["today"] for d in w["days"]] == [False, False, False, True, False], w)
    s = pg.locator("#hRecent .slot").last
    check("week: a lecture says 'פתיחה', its length and its marks", "פתיחה" in s.inner_text() and "60 דקות" in s.inner_text() and (s.get_attribute("aria-label") or "").startswith("פתיחה: אלגברה"), s.inner_text())
    pg.evaluate("document.querySelector('#hRecent .slot').dataset.keep = '1'; document.querySelector('#hCourses button').dataset.keep = '1'; drawHome()")
    check("home drawn again with nothing new: the week and the courses stay in place (the keyboard keeps its place)", pg.locator("[data-keep]").count() == 2)
    pg.context.close()
    pg = home(now="2026-12-20T08:00:00")
    w = pg.evaluate(WEEK)
    check("week: a new week that is still empty shows the week before, and says so", w["name"] == "השבוע הקודם" and w["days"][0]["day"].endswith("13.12") and not any(d["today"] for d in w["days"]), w)
    pg.evaluate("libItems = libItems.filter(e => e.title === 'כוחות'); drawHomeDay()")
    w = pg.evaluate(WEEK)
    check("week: an older week is named by its Sunday, and Friday shows when it has a lecture", w["name"] == "השבוע של 29.11" and len(w["days"]) == 6 and w["days"][5]["slots"], w)
    pg.context.close()

    # ---- one look on every screen of the app ----
    pg = home()
    look = "[document.body, document.querySelector('header')].map(e => getComputedStyle(e).backgroundColor).join(' ')"
    got = {}
    for h in ("", "courses", "t=" + MATR, "c=אלגברה", "how", "settings", "live", ""):
        pg.evaluate("h => { location.hash = h; }", h)
        pg.wait_for_timeout(250)
        got[h] = pg.evaluate(look)
    check("every screen has the same ground and the same top band (nothing changes colour on the way from one to another)", set(got.values()) == {"rgb(246, 243, 233) rgb(220, 235, 223)"}, got)
    pip = pg.evaluate("""async () => {
        const i = document.createElement('iframe'); document.body.append(i);
        Object.defineProperty(window, 'documentPictureInPicture', {value: {requestWindow: async () => i.contentWindow}, configurable: true});
        await openFloat();
        const d = i.contentDocument, cs = e => d.defaultView.getComputedStyle(e), look = () => [cs(d.body).backgroundColor, cs(d.body).color, cs(d.querySelector('.card')).borderRadius, cs(d.querySelector('textarea')).borderRadius, cs(d.querySelector('.pbtn')).borderRadius];
        const day = look(); d.documentElement.dataset.theme = 'dark'; const night = look(); i.remove(); return [day, night]; }""")
    check("the floating window that the browser opens has the colours of the app, by day and at night, and its buttons are round",
          pip == [["rgb(246, 243, 233)", "rgb(23, 38, 31)", "4px", "12px", "8px"], ["rgb(20, 24, 28)", "rgb(234, 239, 243)", "4px", "12px", "8px"]], pip)
    pg.evaluate("location.hash = 'c=אלגברה'")
    pg.wait_for_function("document.querySelectorAll('#cLib .band').length === 2", timeout=5000)
    check("course page: its lectures are rows with their time band, the date beside them", pg.evaluate("[...document.querySelectorAll('#cLib .ld')].map(x => x.textContent)") == ["16.12", "13.12"])
    # ---- corners (Roei, 24.12.2026): what one presses or writes in is round, what shows time is straight ----
    RAD = "s => [...new Set([...document.querySelectorAll(s)].map(e => getComputedStyle(e).borderRadius))]"
    rad = {s: pg.evaluate(RAD, s) for s in ("main .btn:not(.small)", ".lgroup .btn.small", "main input[type=search], main input[type=text], main textarea, main select", ".axstrip, .band", ".tabs, .ptabs, .ctabs", ".ptabs button, .ctabs button")}
    check("corners: buttons and boxes 12 px, a small button in a row 8 px, the axis and the bands 0, a strip 12 px outside and 0 between its items",
          list(rad.values()) == [["12px"], ["8px"], ["12px"], ["0px"], ["12px"], ["0px"]], rad)
    pg.evaluate("location.hash = 'courses'")
    pg.wait_for_function("document.querySelectorAll('#libTabs button').length >= 3", timeout=5000)
    wrap = pg.evaluate("""() => { const t = document.querySelector('#libTabs'), add = t.lastElementChild;
        for (let i = 0; i < 14; i++) { const b = t.firstElementChild.cloneNode(true); b.textContent = 'קורס לבדיקה ' + i; t.insertBefore(b, add); }
        const r = t.getBoundingClientRect(), rows = {};
        for (const b of t.children) { const x = b.getBoundingClientRect(); (rows[Math.round(x.top)] ??= []).push(x); }
        const out = Object.values(rows).map(a => [Math.round(r.right - a[0].right), Math.round(a.at(-1).left - r.left)]);
        return [out, getComputedStyle(t).overflow, document.documentElement.scrollWidth - innerWidth]; }""")
    check("corners: a strip of courses that wraps fills every row to both ends, so its outer corners stay whole", len(wrap[0]) >= 2 and all(abs(v) <= 1 for r in wrap[0] for v in r) and wrap[1:] == ["hidden", 0], wrap)
    pg.focus("#libTabs button")
    pg.keyboard.press("Tab")
    ring = pg.evaluate("(s => [s.content, s.borderTopWidth, s.top])(getComputedStyle(document.activeElement, '::after'))")
    check("corners: the keyboard ring of a strip is drawn inside the item", ring == ['""', "2px", "3px"], ring)
    pg.reload()
    pg.wait_for_function("document.querySelectorAll('#lib .lgroup').length === 2", timeout=5000)
    pg.evaluate("location.hash = ''")
    pg.wait_for_timeout(300)

    # ---- the axis at home, with the mouse ----
    AX = "#resAxis"
    pg.wait_for_function("document.querySelectorAll('#resAxis .bq').length === 1", timeout=5000)   # (the questions come with the transcript)
    check("home axis: a line for each slide, the star and the question", pg.evaluate("[document.querySelector('#resAxis .ticks path').getAttribute('d').split('M').length - 1, document.querySelectorAll('#resAxis .bm').length]") == [3, 1])

    def at(sel, t, lane=False):   # the place of a moment on the axis (3600 s long, from the right)
        pg.evaluate("s => document.querySelector(s).scrollIntoView({block: 'center'})", sel)
        r = pg.locator(sel + " .axstrip").bounding_box()
        return r["x"] + r["width"] * (1 - t / 3600), r["y"] - 14 if lane else r["y"] + r["height"] / 2
    pg.mouse.move(*at(AX, 1900))
    t = tip(pg)
    check("home axis, mouse: the hour and the picture of the slide that was on the screen", t and "10:31:" in t["text"] and "0:31" in t["text"] and "שקף 2 מתוך 3" in t["text"] and t["img"], t)
    pg.wait_for_function("(i => i && i.complete && i.naturalWidth > 0)(document.querySelector('#resAxis .axtip img'))", timeout=4000)
    pg.mouse.move(*at(AX, 1510))
    t = tip(pg)
    check("home axis, mouse: near a star it is the star", t and "10:25:00" in t["text"] and "★" in t["text"], t)
    pg.mouse.move(5, 5)
    check("home axis, mouse: it goes when the mouse leaves", tip(pg) is None)
    pg.mouse.click(*at(AX, 1500))
    pg.wait_for_function("document.querySelector('#pastLines li.hit')", timeout=5000)
    hit = "document.querySelector('#pastLines li.hit')._x.t"
    check("home axis: a press on the star opens the lecture a few seconds before it", pg.evaluate("[decodeURIComponent(location.hash), !document.querySelector('#pastPanelStudy').hidden]") == [f"#t={MATR}&at=1492", True], pg.evaluate("location.hash"))
    pg.evaluate("location.hash = ''")
    pg.wait_for_timeout(500)
    pg.mouse.click(*at(AX, 2700, lane=True))
    pg.wait_for_function("document.activeElement && document.activeElement.matches('#pastQaList .qa')", timeout=5000)
    check("home axis: a press on the question opens it in 'שאלות ותשובות'", pg.is_visible("#pastPanelQa") and "הפיכה" in pg.evaluate("document.activeElement.textContent"))

    # ---- the axis of the lecture ----
    AX = "#pastAxis"
    pg.fill("#pastFind", "") if pg.is_visible("#pastFind") else None
    pg.mouse.click(*at(AX, 2000))
    pg.wait_for_timeout(300)
    check("lecture axis: a press shows that moment in the transcript, one line lit", pg.is_visible("#pastPanelStudy") and pg.evaluate(hit) == 1800 and pg.locator("#pastLines li.hit").count() == 1, pg.evaluate(hit))
    lit = pg.evaluate("(() => { const e = document.querySelector('#pastAxis .axlit'); return [e.hidden, e.style.getPropertyValue('--x'), e.style.width]; })()")
    check("lecture axis: the slide of that moment is lit", lit == [False, "33.33%", "33.33%"], lit)
    pg.fill("#pastFind", "בדקה 5.")
    pg.mouse.click(*at(AX, 3300))
    pg.wait_for_timeout(300)
    check("lecture axis: a search that hides lines is cleared, so the moment shows", pg.input_value("#pastFind") == "" and pg.evaluate(hit) == 3300 and pg.locator("#pastLines li[hidden]").count() == 0)
    pg.mouse.click(*at(AX, 1500))
    pg.wait_for_timeout(300)
    check("lecture axis: a star, a few seconds before it", pg.evaluate(hit) == 1200, pg.evaluate(hit))

    # ---- the keyboard ----
    pg.evaluate("location.hash = ''")
    pg.wait_for_timeout(300)
    pg.evaluate("h => { location.hash = h; }", "t=" + MATR)
    pg.wait_for_function("document.querySelector('#pastTitle').textContent === 'מטריצות'", timeout=5000)
    bar = "#pastAxis .axbar"
    pg.focus("#pastMenu summary")
    pg.keyboard.press("Tab")
    check("keyboard: one stop in the Tab order, right after the menu, a slider with a name", pg.evaluate("s => document.activeElement === document.querySelector(s) && document.activeElement.getAttribute('role') === 'slider' && !!document.activeElement.getAttribute('aria-label')", bar))
    pg.keyboard.press("Home")
    seen = [pg.get_attribute(bar, "aria-valuetext")]
    for _ in range(5):
        pg.keyboard.press("ArrowLeft")
        seen.append(pg.get_attribute(bar, "aria-valuetext"))
    check("keyboard: the left arrow goes on in time - slide, slide, star, slide, question, and stays at the end",
          [x.split(", ")[0] for x in seen] == ["10:05:00", "10:20:00", "10:25:00", "10:40:00", "10:45:00", "10:45:00"] and "★" in seen[2] and "הפיכה" in seen[4], seen)
    check("keyboard: the picture and the hour show", (tip(pg) or {}).get("img"), tip(pg))
    pg.keyboard.press("Escape")
    check("keyboard: Escape hides them", tip(pg) is None)
    pg.keyboard.press("ArrowRight")
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(300)
    check("keyboard: Enter opens the moment", pg.is_visible("#pastPanelStudy") and pg.evaluate(hit) == 2400, pg.evaluate(hit))

    # ---- the ledger ----
    pg.evaluate("location.hash = 'courses'")
    pg.wait_for_function("document.querySelectorAll('#lib .lgroup').length === 2", timeout=5000)
    led = pg.evaluate("[...document.querySelectorAll('#lib .lgroup')].map(g => [g.querySelector('h2 a').textContent, g.querySelectorAll('li').length, [...g.querySelectorAll('.band')].map(b => b.style.width)])")
    check("ledger: a part for each course, each lecture's band as long as the lecture", led == [["אלגברה", 2, ["100%", "50%"]], ["פיזיקה", 2, ["75%", "75%"]]], led)
    pg.click("#lib .lgroup h2 a")
    check("ledger: the course's name opens its page", pg.evaluate("decodeURIComponent(location.hash)") == "#c=אלגברה")
    check("no script errors", pg.errs == [], pg.errs)
    pg.context.close()

    # ---- narrow, large text, high contrast, dark ----
    for width, scheme, a11y in ((320, "light", {}), (390, "dark", {"zoom": 1.25}), (1280, "dark", {"zoom": 1.5, "contrast": True, "read": True})):
        ctx_pg = home(width=width, scheme=scheme)
        ctx_pg.evaluate("a => { Object.assign(a11y, a); a11yApply(); }", a11y)
        wide = {}
        for h in ("", "courses", "t=" + MATR):
            ctx_pg.evaluate("h => { location.hash = h; }", h)
            ctx_pg.wait_for_timeout(400)
            wide[h] = ctx_pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check(f"{width} px, {scheme}, {a11y}: nothing scrolls sideways", all(x <= 0 for x in wide.values()), wide)
        if a11y.get("contrast"):
            check("high contrast: muted text is full ink in this look too", ctx_pg.evaluate("(() => { const s = getComputedStyle(document.querySelector('#pastSub')), b = getComputedStyle(document.body); return s.color === b.color; })()"))
        if not a11y:
            ctx_pg.evaluate("s => document.querySelector(s).scrollIntoView({block: 'center'})", "#pastAxis")
            r = ctx_pg.locator("#pastAxis .axstrip").bounding_box()
            out = []
            for x in (r["x"] + 1, r["x"] + r["width"] - 1):
                ctx_pg.mouse.move(x, r["y"] + 20)
                out.append(ctx_pg.evaluate("(() => { const q = document.querySelector('#pastAxis .axtip').getBoundingClientRect(); return q.left >= 0 && q.right <= innerWidth && q.width > 0; })()"))
            check(f"{width} px: the picture stays on the screen at both ends of the axis", all(out), out)
        check(f"{width} px, {scheme}: no script errors", ctx_pg.errs == [], ctx_pg.errs)
        ctx_pg.context.close()
    b.close()
srv.stop()
print()
print("all passed" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
