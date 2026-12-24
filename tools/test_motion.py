"""The quiet motion of version 2.22, in a real browser: the selected shape of the top tabs and of a choice group slides to the new place
(glideGroup), a mark made now is drawn like a highlighter (sweepLine), and the saved card of the floating window draws its check.
Each one must (a) end in the finished look, (b) stop with the system setting and with "no animations and motion", (c) never break the
page when it cannot be measured. Needs Playwright and Edge or Chrome; skips when missing.
  python3 tools/test_motion.py"""
import json
import os
import sys
import tempfile
import time
import urllib.parse
import urllib.request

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
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


L.save_settings(math={"key": L.keep_secret("AQ.fake"), "ask": True})   # (with a key: the home page is a regular day, where the recording box is; no key is the first-time state, 17.11.2026)
L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"   # (no model here: the pages are not on the first-run download step)
srv = L.AppServer()
assert srv.start()
url = srv.url.rstrip("/")


def cmd(body):
    req = urllib.request.Request(url + "/api/cmd", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-BZM": "1"})
    return json.loads(urllib.request.urlopen(req, timeout=10).read())


def launch(p):
    for kw in ({"channel": "msedge"}, {"channel": "chrome"}, {}):
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:
            continue
    return None


# where the selected shape is, and where the glide is (both relative to the group; the glide may still be moving)
GEOM = """(sel) => { const box = document.querySelector(sel), g = box.querySelector(':scope > .glide'),
    cur = box.querySelector('[aria-current="page"],[aria-selected="true"],[aria-pressed="true"]');
  if (!g || !cur) return null;
  const gt = getComputedStyle(g).transform, m = gt && gt !== 'none' ? new DOMMatrix(gt) : null;
  return {on: box.classList.contains('glide-on'), x: m ? m.m41 : 0, y: m ? m.m42 : 0, w: parseFloat(getComputedStyle(g).width), h: parseFloat(getComputedStyle(g).height),
          cx: cur.offsetLeft, cy: cur.offsetTop, cw: cur.offsetWidth, ch: cur.offsetHeight, curBg: getComputedStyle(cur).backgroundColor,
          gBg: getComputedStyle(g).backgroundColor, tr: getComputedStyle(g).transitionDuration}; }"""


def settle(pg, sel, limit_ms=3000):
    """The glide's place once it has got there: a busy computer can start the slide late (the page draws the new screen first), so wait for it, up to `limit_ms`, instead of one fixed pause."""
    gm = None
    for _ in range(limit_ms // 100):
        pg.wait_for_timeout(100)
        gm = pg.evaluate(GEOM, sel)
        if at(gm):
            return gm
    return gm


def at(gm):
    return gm and all(abs(gm[a] - gm[b]) < 1.5 for a, b in (("x", "cx"), ("y", "cy"), ("w", "cw"), ("h", "ch")))


with sync_playwright() as p:
    b = launch(p)
    if b is None:
        import _browser
        _browser.skip_or_fail("no browser for Playwright")

    def page(motion="no-preference", scheme="light", path="/", w=1100):
        pg = b.new_context(viewport={"width": w, "height": 900}, locale="he-IL", reduced_motion=motion, color_scheme=scheme).new_page()
        pg.errs = []
        pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        pg.goto(url + path)
        pg.wait_for_timeout(1200)
        pg.evaluate("document.querySelectorAll('.modal').forEach(m => { if (m.id !== 'consent') m.hidden = true })")
        return pg

    # ---- the top tabs ----
    for scheme in ("light", "dark"):
        pg = page(scheme=scheme)
        g = pg.evaluate(GEOM, ".nav")
        check(f"top tabs, {scheme}: the glide sits under the current tab and the tab leaves its own background to it", g and g["on"] and at(g) and g["curBg"] == "rgba(0, 0, 0, 0)", g)
        check(f"top tabs, {scheme}: the glide has the sunk-paper look of the selected tab ('where am I', never green)", g and g["gBg"] != "rgba(0, 0, 0, 0)")
        pg.click('[data-nav="courses"]')
        pg.wait_for_timeout(120)
        mid = pg.evaluate(GEOM, ".nav")
        end = settle(pg, ".nav")
        check(f"top tabs, {scheme}: after the click it slides (still on its way a moment later) and ends exactly under the new tab",
              mid and end and not at(mid) and at(end) and mid["tr"] != "0s", (mid, end))
        for tab in ("how", "settings", "home"):
            pg.click(f'[data-nav="{tab}"]')
            gm = settle(pg, ".nav")
            check(f"top tabs, {scheme}: '{tab}' ends under its tab", at(gm), gm)
        check(f"top tabs, {scheme}: no script errors", pg.errs == [], pg.errs)
        pg.context.close()

    # ---- motion off: the system setting, and the app's own switch ----
    pg = page(motion="reduce")
    pg.click('[data-nav="courses"]')
    pg.wait_for_timeout(60)
    g = pg.evaluate(GEOM, ".nav")
    check("system motion off: the glide jumps (no transition) and is already under the new tab", at(g) and g["tr"] == "0s", g)
    pg.context.close()
    pg = page()
    pg.evaluate("document.documentElement.classList.add('a-still')")
    pg.click('[data-nav="how"]')
    pg.wait_for_timeout(60)
    g = pg.evaluate(GEOM, ".nav")
    check("'no animations and motion' in the app: the glide jumps and is already under the new tab", at(g) and g["tr"] == "0s", g)
    pg.context.close()

    # ---- a narrow window: the tabs wrap onto their own row, the glide still follows ----
    pg = page(w=360)
    pg.click('[data-nav="settings"]')
    gm = settle(pg, ".nav")
    check("360px: the tabs wrap and the glide ends under the current tab", at(gm), gm)
    check("360px: nothing scrolls sideways", pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"))
    pg.context.close()

    # ---- a choice group: the language of a recording (home), and a group that is hidden ----
    pg = page()
    pg.evaluate("location.hash = 'rec'")   # (the recording panel opens from "המשך באפליקציה" of the quick-start window: #rec; the home screen has no tile for it any more)
    pg.wait_for_timeout(500)
    LANG = ".seg:has([data-lang])"
    g = pg.evaluate(GEOM, LANG)
    check("choice group: the glide sits under the chosen button, soft green with the green edge", g and g["on"] and at(g) and g["curBg"] == "rgba(0, 0, 0, 0)", g)
    pg.evaluate("document.querySelector('.seg [data-lang=en]').click()")
    check("choice group: choosing the other one ends the glide under it, and only one button is chosen",
          at(settle(pg, LANG)) and pg.evaluate("document.querySelectorAll('.seg [data-lang][aria-pressed=true]').length") == 1)
    hidden = pg.evaluate("""() => { const z = document.querySelector('#a11yZoom'), b = z.querySelector('button'); b.setAttribute('aria-pressed', 'true'); return {glide: !!z.querySelector(':scope > .glide'), on: z.classList.contains('glide-on'),
        bg: getComputedStyle(b).backgroundColor, w: z.offsetWidth}; }""")
    check("a group that is not on screen cannot be measured: it does nothing, the button keeps its own soft green", hidden["w"] == 0 and not hidden["on"] and hidden["bg"] == "rgb(220, 235, 223)", hidden)
    pg.evaluate("document.querySelector('[data-nav=settings]').click()")
    pg.wait_for_timeout(300)
    pg.evaluate("document.querySelectorAll('#setTabs > *').forEach(x => { if (/נגישות/.test(x.textContent)) x.click() })")
    g = settle(pg, "#a11yZoom")
    check("...and when it is shown (settings, accessibility) the glide appears under the chosen button", g and g["on"] and at(g), g)
    pg.evaluate("document.querySelector('#a11yZoom [data-v=\"1.25\"]') && document.querySelector('#a11yZoom [data-v=\"1.25\"]').click()")
    g = settle(pg, "#a11yZoom")
    check("...and it follows a choice made there (zoom changes the sizes: the glide is measured again)", g and at(g), g)
    check("choice group: no script errors", pg.errs == [], pg.errs)
    pg.context.close()

    # ---- a mark made now ----
    SWEEP = """(fresh) => {
      const ol = document.createElement('ol'); ol.className = 'lines'; ol.id = 'probe'; document.body.appendChild(ol);
      appendLine(ol, {t: 1, c: '00:01', x: 'שורה לפני הסימון'}, fresh);
      appendLine(ol, {t: 2, c: '00:02', x: 'שורה אחרת'}, fresh);
      appendLine(ol, {t: 3, c: '00:03', x: '[סימון: חשוב]'}, fresh);
      const lis = [...ol.children];
      return lis.map(l => ({cls: l.className, anim: getComputedStyle(l).animationName, star: !!l.querySelector('.mstar'),
                            starAnim: l.querySelector('.mstar') ? getComputedStyle(l.querySelector('.mstar')).animationName : ''})); }"""
    BAND = """() => { const probe = document.createElement('i'); probe.style.background = 'var(--mark-line)'; document.body.appendChild(probe);
      const band = getComputedStyle(probe).backgroundColor; probe.remove();
      return [...document.querySelectorAll('#probe li')].map(l => { const s = getComputedStyle(l);
        return {band: s.backgroundColor === band || (s.backgroundImage.indexOf('linear-gradient') >= 0 && s.backgroundSize.split(' ')[0] === '100%' && s.backgroundColor === 'rgba(0, 0, 0, 0)'), cls: l.className}; }); }"""
    for scheme in ("light", "dark"):
        pg = page(scheme=scheme)
        r = pg.evaluate(SWEEP, True)
        check(f"a mark made now, {scheme}: the line before it and the mark row are drawn (the band sweeps), the ★ pops",
              "sweep" in r[1]["cls"] and "marked" in r[1]["cls"] and "sweep" in r[2]["cls"] and r[1]["anim"] == "hv-sweep" and r[1]["starAnim"] == "hv-pop", r)
        check(f"a mark made now, {scheme}: the line before the one marked is left alone", r[0]["cls"] == "" and r[0]["anim"] == "none", r)
        pg.wait_for_timeout(1500)
        done = pg.evaluate(BAND)
        check(f"a mark made now, {scheme}: when it is over, the class is gone and both lines are the plain highlighter band",
              all("sweep" not in x["cls"] for x in done) and done[1]["band"] and done[2]["band"] and not done[0]["band"], done)
        check(f"a mark made now, {scheme}: no script errors", pg.errs == [], pg.errs)
        pg.context.close()
    pg = page()
    r = pg.evaluate(SWEEP, False)
    check("a lecture that is opened (not made now): the marks are the finished band, nothing is drawn", all("sweep" not in x["cls"] and x["anim"] == "none" for x in r) and "marked" in r[1]["cls"], r)
    pg.context.close()
    for why, setup, motion in (("system motion off", "", "reduce"), ("app motion off", "document.documentElement.classList.add('a-still')", "no-preference")):
        pg = page(motion=motion)
        pg.evaluate(setup or "0")
        r = pg.evaluate(SWEEP, True)
        band = pg.evaluate(BAND)
        check(f"a mark made now, {why}: no animation, and the band is already the whole line", r[1]["anim"] == "none" and r[1]["starAnim"] == "none" and band[1]["band"] and band[2]["band"], (r, band))
        pg.context.close()

    # ---- hover (17.12.2026): a button is coloured, never moved: no rise, no shadow; an outline (ghost) button fills soft green ----
    PICK = """() => { const b = [...document.querySelectorAll('button.btn,button.go,button.app,.kinds button')].find(x => x.offsetParent && !x.disabled);
                      if (!b) return false; b.id = b.id || 'hovme'; return '#' + b.id; }"""
    LOOK = "s => { const c = getComputedStyle(document.querySelector(s)); return {tr: c.translate, tf: c.transform, sh: c.boxShadow, bg: c.backgroundColor}; }"
    for path in ("/", "/quick"):
        for why, setup, motion in (("motion on", "", "no-preference"), ("system motion off", "", "reduce"),
                                   ("app motion off", "document.documentElement.classList.add('a-still')", "no-preference")):
            pg = page(motion=motion, path=path)
            pg.evaluate(setup or "0")
            sel = pg.evaluate(PICK)
            if not sel:
                check(f"hover {path}: a button to point at", False)
                pg.context.close()
                continue
            pg.mouse.move(0, 0)
            rest = pg.evaluate(LOOK, sel)
            pg.hover(sel)
            pg.wait_for_timeout(400)
            on = pg.evaluate(LOOK, sel)
            check(f"hover {path}, {why}: the button does not move and gets no shadow",
                  on["tr"] in ("none", "0px") and on["tf"] == rest["tf"] and on["sh"] == rest["sh"], (rest, on))
            pg.context.close()
    # an outline button is filled with the soft green under the mouse, on every page that has one
    SOFT = """() => { const t = document.createElement('i'); t.style.color = 'var(--accent-soft)'; document.body.append(t);
                      const c = getComputedStyle(t).color; t.remove(); return c; }"""
    for path, css in (("/", "button.btn.ghost:not(.hstop)"), ("/quick", ".kinds button:not([aria-checked=true])")):
        pg = page(path=path)
        sel = pg.evaluate("c => { const b = [...document.querySelectorAll(c)].find(x => x.offsetParent && !x.disabled); if (!b) return false; b.id = b.id || 'hovghost'; return '#' + b.id; }", css)
        if sel:
            pg.hover(sel); pg.wait_for_timeout(300)
            check(f"hover {path}: an outline button fills with the soft green", pg.evaluate(LOOK, sel)["bg"] == pg.evaluate(SOFT), (pg.evaluate(LOOK, sel), pg.evaluate(SOFT)))
        else:
            check(f"hover {path}: an outline button to point at", False)
        pg.context.close()

    # ---- the real way a mark arrives in a lecture that is running: pollLive, with a made-up /api/live ----
    batches = [
        {"items": [{"t": 1, "c": "00:01", "x": "שורה ראשונה"}, {"t": 2, "c": "00:02", "x": "שורה שנייה"}, {"t": 3, "c": "00:03", "x": "[סימון: חשוב]"}], "total": 3},
        {"items": [{"t": 4, "c": "00:04", "x": "שורה שלישית"}, {"t": 5, "c": "00:05", "x": "המרצה אומר משהו חשוב"}, {"t": 6, "c": "00:06", "x": "[סימון: חשוב]"}], "total": 6},
    ]

    def live_route(route):
        since = int(route.request.url.split("since=")[-1].split("&")[0] or 0)
        d = dict(batches[0] if since == 0 else batches[1] if since == 3 else {"items": [], "total": 6})
        d.update({"pending": 0, "draft": "", "ended": False, "info": {"started_ts": 0}, "lag": 0})
        route.fulfill(status=200, content_type="application/json", body=json.dumps(d))

    pg = b.new_context(viewport={"width": 1100, "height": 900}, locale="he-IL").new_page()
    pg.errs = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.route("**/api/live*", live_route)
    pg.goto(url + "/#live")
    pg.wait_for_timeout(700)
    pg.evaluate("document.querySelectorAll('.modal').forEach(m => { if (m.id !== 'consent') m.hidden = true })")
    first = pg.evaluate("[...document.querySelectorAll('#liveLines li')].map(l => l.className)")
    check("a lecture that is running, first look: what was already said (with a mark) is the finished band, nothing is drawn",
          len(first) == 3 and all("sweep" not in c for c in first) and "mark" in first[2] and "marked" in first[1], first)
    seen = []
    for _ in range(14):   # (a poll is every second: catch the moment the new mark comes in)
        pg.wait_for_timeout(120)
        seen.append(pg.evaluate("[...document.querySelectorAll('#liveLines li')].map(l => l.className)"))
        if any("sweep" in c for c in seen[-1]):
            break
    now = seen[-1]
    check("...a mark that comes in while it runs: the line before it and the mark row are drawn", len(now) == 6 and "sweep" in now[4] and "marked" in now[4] and "sweep" in now[5], now)
    check("...and the old mark is not drawn again", "sweep" not in now[1] and "sweep" not in now[2], now)
    pg.wait_for_timeout(1500)
    done = pg.evaluate("[...document.querySelectorAll('#liveLines li')].map(l => l.className)")
    check("...and later the class is gone and both marks are the same finished band", all("sweep" not in c for c in done) and "marked" in done[4] and "marked" in done[1], done)
    check("a lecture that is running: no script errors", pg.errs == [], pg.errs)
    pg.context.close()

    # ---- the small window: the saved card and the mark ----
    st = L.load_settings().get("a11y_still")
    app = json.loads(urllib.request.urlopen(url + "/api/app", timeout=10).read())
    check("/api/app tells the small window whether motion is off", app.get("still") is bool(st) or app.get("still") == bool(st), app.get("still"))
    SAVED = """() => { sawLive = true; savedGone = ''; drawSaved({done: true, saved: {f: 'c/t', course: 'קורס', minutes: 12, slides: 3}});
      const t = document.querySelector('#saved .tick'), path = t.querySelector('svg path');
      return {shown: !document.querySelector('#saved').hidden, svg: !!path, dash: path ? getComputedStyle(path).strokeDasharray : '', anim: getComputedStyle(t).animationName,
              drawAnim: path ? getComputedStyle(path).animationName : '', stroke: path ? getComputedStyle(path).stroke : '', ink: getComputedStyle(t).color,
              text: document.querySelector('#saved').textContent.indexOf('ההרצאה נשמרה בהצלחה') >= 0}; }"""
    for scheme in ("light", "dark"):
        pg = page(scheme=scheme, path="/mini")
        r = pg.evaluate(SAVED)
        check(f"small window, {scheme}: the saved card has a check that draws itself in the green chip", r["shown"] and r["svg"] and r["anim"] == "hv-pop" and r["drawAnim"] == "hv-draw" and r["stroke"] == r["ink"] and r["text"], r)
        pg.evaluate("toast(MARKED)")
        sa = pg.evaluate("getComputedStyle(document.querySelector('#toast .star')).animationName")
        check(f"small window, {scheme}: the ★ of the mark message pops once", sa == "hv-pop", sa)
        check(f"small window, {scheme}: no script errors", pg.errs == [], pg.errs)
        pg.context.close()
    pg = page(motion="reduce", path="/mini")
    r = pg.evaluate(SAVED)
    check("small window, system motion off: the check is just there (finished, not hidden mid-draw)", r["shown"] and r["svg"] and r["anim"] == "none" and r["drawAnim"] == "none", r)
    pg.context.close()
    # the app's "no animations and motion" reaches the small window through /api/app
    cmd({"action": "a11y_still", "on": True})
    pg = page(path="/mini")
    pg.wait_for_timeout(2500)
    check("small window: 'no animations and motion' chosen in the app is applied there", pg.evaluate("document.documentElement.classList.contains('a-still')"))
    r = pg.evaluate(SAVED)
    check("...and then the check is just there", r["shown"] and r["svg"] and r["anim"] == "none" and r["drawAnim"] == "none", r)
    pg.context.close()
    cmd({"action": "a11y_still", "on": False})
    pg = page(path="/mini")
    pg.wait_for_timeout(2500)
    check("small window: with the switch off again, the class is gone", not pg.evaluate("document.documentElement.classList.contains('a-still')"))
    pg.context.close()
    # ---- waiting for an answer: three quiet lines, not "חושב... N שניות" (the floating window; ask.js is the same code in the app) ----
    WAITING = """() => { const a = document.querySelector('.askp .qa .a'); if (!a) return null; const ls = [...a.querySelectorAll('.sk')];
      const st = ls.map(l => getComputedStyle(l)), probe = document.createElement('i'); probe.style.background = 'var(--sk)'; document.querySelector('.askp').appendChild(probe);
      const soft = getComputedStyle(probe).backgroundColor; probe.remove();
      return {wait: a.classList.contains('wait'), n: ls.length, hidden: ls.every(l => l.getAttribute('aria-hidden') === 'true'), text: a.textContent.trim(),
              widths: ls.map(l => Math.round(100 * l.offsetWidth / (a.clientWidth - 26))), h: ls.map(l => l.offsetHeight), anim: st.map(x => x.animationName),
              dur: st[0] ? st[0].animationDuration : '', ease: st[0] ? st[0].animationTimingFunction : '', bg: st[0] ? st[0].backgroundColor : '', soft: soft,
              img: st[0] ? st[0].backgroundImage : '', live: [...document.querySelectorAll('.askp [role=status]')].map(x => x.textContent).join('|'),
              body: document.body.textContent.indexOf('שניות') >= 0 && document.querySelector('.askp .qa') && document.querySelector('.askp .qa').textContent.indexOf('שניות') >= 0}; }"""
    held = []

    def hold_ask(route):
        held.append(route)

    def live_app(route):   # the ask box of the small window is there only while a lecture runs (with none it shows "התחלת הרצאה")
        resp = route.fetch()
        d = resp.json()
        d["session"] = {"kind": "live", "done": False, "course": "פיזיקה", "started": 1, "ready": True}
        route.fulfill(response=resp, body=json.dumps(d))

    def waiting_page(motion="no-preference", scheme="light", still=False):
        pg = page(motion=motion, scheme=scheme, path="/mini")
        pg.route("**/api/app*", live_app)
        pg.reload()
        pg.wait_for_selector(".askp button.here", state="visible", timeout=10000)
        if still:
            pg.evaluate("document.documentElement.classList.add('a-still')")
        del held[:]
        pg.route("**/api/ask", hold_ask)
        pg.evaluate("void box.askHere('מה זה מומנט כיפוף?')")
        pg.wait_for_timeout(700)
        return pg

    def close_waiting(pg):
        for r in held:
            try:
                r.abort()
            except Exception:
                pass
        del held[:]
        pg.context.close()

    for scheme in ("light", "dark"):
        pg = waiting_page(scheme=scheme)
        w = pg.evaluate(WAITING)
        check(f"waiting, {scheme}: three aria-hidden lines in the answer card, and no words or seconds in it",
              w and w["wait"] and w["n"] == 3 and w["hidden"] and w["text"] == "" and not w["body"], w)
        check(f"waiting, {scheme}: the lines are about 92%, 78% and 55% wide, different, and thin", w and [abs(a - b) <= 3 for a, b in zip(w["widths"], (92, 78, 55))] == [True] * 3 and max(w["h"]) <= 10, w)
        check(f"waiting, {scheme}: they shimmer in a 1.6 s linear loop", w and set(w["anim"]) == {"hv-skshine"} and w["dur"] == "1.6s" and w["ease"] == "linear", w)
        check(f"waiting, {scheme}: the screen reader's status line says 'חושב' (and only that)", w and w["live"].strip("|") == "חושב", w and w["live"])
        pg.wait_for_timeout(2100)
        w2 = pg.evaluate(WAITING)
        check(f"waiting, {scheme}: two seconds later the card is the same (no counter)", w2 and w2["text"] == "" and not w2["body"] and w2["n"] == 3, w2)
        # the first text comes
        held[0].fulfill(status=200, content_type="text/plain; charset=utf-8", body="המרצה הסביר שמומנט כיפוף הוא כוח כפול מרחק.")
        pg.wait_for_timeout(700)
        d = pg.evaluate("() => { const a = document.querySelector('.askp .qa .a'); return {sk: a.querySelectorAll('.sk').length, wait: a.classList.contains('wait'), text: a.textContent}; }")
        check(f"waiting, {scheme}: with the first text the lines are gone and the answer is there", d["sk"] == 0 and not d["wait"] and "מומנט כיפוף" in d["text"], d)
        check(f"waiting, {scheme}: no script errors", pg.errs == [], pg.errs)
        pg.context.close()
    # an error, and a stop (the stop button is the same button while it waits)
    pg = waiting_page()
    held[0].fulfill(status=500, content_type="application/json", body=json.dumps({"error": "לא הצלחתי לקבל תשובה."}))
    pg.wait_for_timeout(700)
    d = pg.evaluate("() => { const a = document.querySelector('.askp .qa .a'); return {sk: a.querySelectorAll('.sk').length, wait: a.classList.contains('wait'), text: a.textContent, err: a.parentElement.classList.contains('err')}; }")
    check("waiting: an error replaces the lines with the message", d["sk"] == 0 and not d["wait"] and d["err"] and "לא הצלחתי" in d["text"], d)
    pg.context.close()
    pg = waiting_page()
    pg.click(".askp button.here")
    pg.wait_for_timeout(500)
    d = pg.evaluate("() => { const a = document.querySelector('.askp .qa .a'); return {sk: a.querySelectorAll('.sk').length, wait: a.classList.contains('wait'), text: a.textContent}; }")
    check("waiting: a stop replaces the lines with '(נעצר)'", d["sk"] == 0 and not d["wait"] and "נעצר" in d["text"], d)
    close_waiting(pg)
    # motion off: the lines stay, still
    for why, kw in (("system motion off", {"motion": "reduce"}), ("app motion off (a-still)", {"still": True})):
        pg = waiting_page(**kw)
        w = pg.evaluate(WAITING)
        check(f"waiting, {why}: the three lines are still there, not animated, plain line green", w and w["n"] == 3 and set(w["anim"]) == {"none"} and w["bg"] == w["soft"] and min(w["h"]) > 0, w)
        close_waiting(pg)
    # a narrow screen: the card does not push the page sideways
    pg = waiting_page()
    pg.set_viewport_size({"width": 320, "height": 700})
    pg.wait_for_timeout(200)
    check("waiting, 320 px: nothing scrolls sideways", pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"))
    close_waiting(pg)

    # ---------- five small motions of 24.12.2026 ----------
    GREEN = """v => { const t = document.createElement('i'); t.style.color = 'var(' + v + ')'; document.body.append(t); const c = getComputedStyle(t).color; t.remove(); return c; }"""
    OFF = (("system motion off", {"motion": "reduce"}), ("app motion off", {"still": True}))   # the two switches

    # ---- 1. "התחלת הרצאה" answers the press ----
    def quick(motion="no-preference", scheme="light", still=False, model="ready", tx=1):
        """The quick-start window with a server of our own: start_live waits until the test answers it (pg.held), quick_close is counted."""
        pg = b.new_context(viewport={"width": 440, "height": 560}, locale="he-IL", reduced_motion=motion, color_scheme=scheme).new_page()
        pg.errs, pg.held, pg.closed, pg.model = [], [], [], model
        pg.on("pageerror", lambda e: pg.errs.append(str(e)))

        def app_route(route):
            resp = route.fetch()
            d = resp.json()
            d["models"] = {"he": {"state": pg.model}, "en": {"state": "ready"}}
            d["still"] = still
            d["a11y"] = {"tx": tx}
            route.fulfill(response=resp, body=json.dumps(d))

        def cmd_route(route):
            a = json.loads(route.request.post_data)["action"]
            if a == "start_live":
                pg.held.append(route)
                return
            if a == "quick_close":
                pg.closed.append(time.time())
            route.fulfill(status=200, content_type="application/json", body='{"ok": true}')
        pg.route("**/api/app*", app_route)
        pg.route("**/api/cmd", cmd_route)
        pg.goto(url + "/quick")
        pg.wait_for_timeout(900)
        pg.evaluate("setKind('he')")
        return pg

    GO = """() => { const g = document.querySelector('#go'), s = getComputedStyle(g), p = g.querySelector('path'), ps = p && getComputedStyle(p), r = g.getBoundingClientRect();
      return {text: g.textContent, off: g.disabled, op: s.opacity, bg: s.backgroundColor, h: Math.round(r.height), check: !!p, anim: ps ? ps.animationName : '', dur: ps ? ps.animationDuration : '',
              dash: ps ? ps.strokeDashoffset : '', side: document.documentElement.scrollWidth > document.documentElement.clientWidth, down: document.documentElement.scrollHeight - document.documentElement.clientHeight,
              fits: g.scrollWidth <= g.clientWidth}; }"""
    for scheme in ("light", "dark"):
        pg = quick(scheme=scheme)
        rest = pg.evaluate(GO)
        pg.click("#go")
        pg.wait_for_timeout(100)
        g = pg.evaluate(GO)
        check(f"start, {scheme}: at once 'מתחיל...', not pressable, still the solid green, no check yet",
              g["text"] == "מתחיל..." and g["off"] and g["op"] == "1" and g["bg"] == pg.evaluate(GREEN, "--accent") and not g["check"], g)
        pg.wait_for_timeout(1900)
        g = pg.evaluate(GO)
        check(f"start, {scheme}: the look every 1.5 s does not write over it", g["text"] == "מתחיל..." and g["off"] and g["op"] == "1", g)
        pg.held[0].fulfill(status=200, content_type="application/json", body='{"ok": true}')
        pg.wait_for_function("document.querySelector('#go path')")
        g = pg.evaluate(GO)
        check(f"start, {scheme}: the server said yes: 'ההרצאה מתחילה' with a check that is drawn in 0.35 s", g["text"] == "ההרצאה מתחילה" and g["anim"] == "hv-draw" and g["dur"] == "0.35s" and g["off"], g)
        t0 = time.time()
        while not pg.closed and time.time() - t0 < 3:
            pg.wait_for_timeout(30)
        end = pg.evaluate(GO)
        check(f"start, {scheme}: the window closes once the check is whole", len(pg.closed) == 1 and float(end["dash"].replace("px", "")) == 0, (pg.closed, end))
        pg.wait_for_timeout(1700)
        end = pg.evaluate(GO)
        check(f"start, {scheme}: a later look changes nothing, and the button kept its size", end["text"] == "ההרצאה מתחילה" and end["h"] == rest["h"] and end["down"] == rest["down"], (rest, end))
        check(f"start, {scheme}: no script errors", pg.errs == [], pg.errs)
        pg.context.close()
    for why, kw in OFF:
        pg = quick(**kw)
        pg.click("#go")
        pg.wait_for_timeout(100)
        pg.evaluate("window.timers = []; const st = window.setTimeout; window.setTimeout = (...a) => { if (a[0]) window.timers.push([a[1], String(a[0]).slice(0, 80)]); return st(...a); }")
        pg.held[0].fulfill(status=200, content_type="application/json", body='{"ok": true}')
        pg.wait_for_timeout(300)
        g = pg.evaluate(GO)
        check(f"start, {why}: the whole check at once, and the window closes with no timer", g["check"] and g["anim"] == "none" and float(g["dash"].replace("px", "")) == 0 and len(pg.closed) == 1 and pg.evaluate("window.timers") == [], (pg.evaluate("window.timers"), g, pg.closed))
        pg.context.close()
    for why, answer, then in (("an error", {"ok": False, "error": "משהו השתבש"}, "התחלת הרצאה"), ("the model is missing", {"ok": False, "model_missing": True}, "הורדת מודל")):
        pg = quick()
        pg.click("#go")
        pg.wait_for_timeout(100)
        if "model_missing" in answer:
            pg.model = "missing"
        pg.held[0].fulfill(status=200, content_type="application/json", body=json.dumps(answer))
        pg.wait_for_timeout(500)
        g = pg.evaluate(GO)
        check(f"start, {why}: no check, the button is what it was and can be pressed, nothing closed", not g["check"] and g["text"].startswith(then) and not g["off"] and not pg.closed, (g, pg.closed))
        if "error" in answer:
            check("start, an error: the message shows", pg.inner_text("#msg") == "משהו השתבש")
        pg.context.close()
    pg = quick(tx=1.4)
    a = pg.evaluate(GO)
    pg.click("#go")
    pg.wait_for_timeout(100)
    m = pg.evaluate(GO)
    pg.held[0].fulfill(status=200, content_type="application/json", body='{"ok": true}')
    pg.wait_for_timeout(200)
    z = pg.evaluate(GO)
    check("start, text at 140%: the words fit in the button and the page does not get longer or wider", all(x["fits"] and x["h"] == a["h"] and x["down"] == a["down"] and x["side"] == a["side"] for x in (m, z)), (a, m, z))
    pg.context.close()

    # ---- 2. an answer gets clear as it comes ----
    # the page's fetch gives /api/ask a stream of our own: piece(text) sends a piece, finish() ends it
    STREAM = """() => { const real = window.fetch; window.fetch = (u, o) => {
        if (!String(u).includes('/api/ask')) return real(u, o);
        const enc = new TextEncoder();
        return Promise.resolve(new Response(new ReadableStream({start(c) { window.piece = t => c.enqueue(enc.encode(t)); window.finish = () => c.close();
          if (o.signal) o.signal.addEventListener('abort', () => { try { c.error(new DOMException('stop', 'AbortError')); } catch (e) {} }); }}), {status: 200})); }; }"""
    # what the student sees right after a piece: the whole text, and the parts that are still getting clear (by their order), with when each is done
    LOOK2 = """() => { const a = [...document.querySelectorAll('.askp .qa .a, #sumLive .a')].pop(), f = [...a.querySelectorAll('.fresh')].map(e => { const an = e.getAnimations()[0], c = an && an.effect.getComputedTiming();
        return {w: e.textContent, mx: e.classList.contains('mx'), end: c ? c.endTime - (an.currentTime || 0) : 0, wait: c ? c.delay : 0, dur: c ? c.duration : 0, tf: getComputedStyle(e).transform, name: getComputedStyle(e).animationName}; });
      return {text: [...a.querySelectorAll('.mx')].length + '|' + a.innerText, f, html: a.innerHTML}; }"""
    PLAIN2 = "t => { const x = document.createElement('div'); BZMAsk.render(document, x, BZMAsk.answerText(t), {collect: []}); return x.innerHTML; }"
    PIECES = ["המרצה הסביר **את הנגזרת** של", " הפונקציה $x^2$, והיא **חשובה מאוד** [00:20:44]. אחר כך", " הוא נתן דוגמה עם $\\frac{1}{x}$ (00:21:10).\n- סעיף ראשון\n- סעיף שני"]

    def fresh_words(r):
        return [x["w"] for x in r["f"]]

    def ask_page(path="/mini", kw=None, ask="void box.askHere('מה זו נגזרת?')"):
        kw = dict(kw or {})
        still = kw.pop("still", False)
        pg = page(path=path, **kw)
        if path == "/mini":
            pg.route("**/api/app*", live_app)
            pg.reload()
            pg.wait_for_selector(".askp button.here", state="visible", timeout=10000)
        pg.wait_for_function("!!window.katex")
        if still:
            pg.evaluate("document.documentElement.classList.add('a-still')")
        pg.evaluate(STREAM)
        if ask:
            pg.evaluate(ask)
            pg.wait_for_function("!!window.piece")
        return pg

    for scheme in ("light", "dark"):
        pg = ask_page(kw={"scheme": scheme})
        one = pg.evaluate("async t => { piece(t); await new Promise(r => setTimeout(r, 20)); return (" + LOOK2 + ")(); }", PIECES[0])
        check(f"answer, {scheme}: the first piece: all its words are in the page at once and get clear one after the other",
              one["text"].endswith("המרצה הסביר את הנגזרת של") and fresh_words(one) == ["המרצה", "הסביר", "את", "הנגזרת", "של"]
              and [x["wait"] for x in one["f"]] == sorted(x["wait"] for x in one["f"]) and one["f"][-1]["wait"] > 0 and {x["name"] for x in one["f"]} == {"hv-fresh"}, one)
        check(f"answer, {scheme}: opacity only (nothing moves), 0.2 s a word, the whole piece within 0.4 s", all(x["tf"] == "none" and x["dur"] == 200 and x["end"] <= 400 for x in one["f"]), one["f"])
        pg.wait_for_timeout(600)
        check(f"answer, {scheme}: once it is clear, no span is left", pg.evaluate(LOOK2)["html"] == pg.evaluate(PLAIN2, PIECES[0]), pg.evaluate(LOOK2)["html"])
        two = pg.evaluate("async t => { piece(t); await new Promise(r => setTimeout(r, 20)); return (" + LOOK2 + ")(); }", PIECES[1])
        w = fresh_words(two)
        check(f"answer, {scheme}: the second piece: only what is new, from its first word; the formula is one unit", w[0] == "הפונקציה" and "הסביר" not in w and sum(x["mx"] for x in two["f"]) == 1 and w[-1] == "כך" and "חשובה" in w and all(x["end"] <= 400 for x in two["f"]), w)
        pg.wait_for_timeout(600)
        pg.evaluate("t => { piece(t); finish(); }", PIECES[2])
        pg.wait_for_timeout(60)
        three = pg.evaluate(LOOK2)
        check(f"answer, {scheme}: the last piece also gets clear, though the answer is over", "דוגמה" in fresh_words(three) and "הפונקציה" not in fresh_words(three), fresh_words(three))
        pg.wait_for_timeout(700)
        end = pg.evaluate(LOOK2)
        check(f"answer, {scheme}: the end is exactly the plain answer", end["html"] == pg.evaluate(PLAIN2, "".join(PIECES)) and not end["f"] and "**" not in end["text"] and "00:20:44" not in end["text"], (end["html"], pg.evaluate(PLAIN2, "".join(PIECES))))
        check(f"answer, {scheme}: no script errors", pg.errs == [], pg.errs)
        pg.context.close()
    # pieces that cut a formula, a time and a bold in the middle; and pieces that come faster than the words get clear
    pg = ask_page()
    pg.evaluate("piece('הזמן של $x^')")
    pg.wait_for_timeout(500)
    r = pg.evaluate("async () => { piece('2$ הוא **חש'); await new Promise(r => setTimeout(r, 20)); return (" + LOOK2 + ")(); }")
    check("answer, a formula cut in the middle: what came after it is new, what was before is not", fresh_words(r) == ["הוא", "חש"], fresh_words(r))
    pg.wait_for_timeout(500)
    r = pg.evaluate("async () => { piece('וב** מאוד [00:2'); await new Promise(r => setTimeout(r, 20)); return (" + LOOK2 + ")(); }")
    check("answer, a bold cut in the middle: the word already shown does not blink", fresh_words(r)[0] == "מאוד", fresh_words(r))
    pg.wait_for_timeout(500)
    r = pg.evaluate("async () => { piece('0:44] ואז סוף'); await new Promise(r => setTimeout(r, 20)); return (" + LOOK2 + ")(); }")
    check("answer, a time cut in the middle: it leaves, and only the new words get clear", fresh_words(r) == ["ואז", "סוף"], fresh_words(r))
    pg.wait_for_timeout(500)
    r = pg.evaluate("""async () => { piece(' אחת שתיים שלוש ארבע חמש'); await new Promise(r => setTimeout(r, 120)); const a = [...document.querySelectorAll('.fresh')], o = getComputedStyle(a[0]).opacity, w = a[0].textContent;
        piece(' שש'); await new Promise(r => setTimeout(r, 20)); const b = [...document.querySelectorAll('.fresh')].find(e => e.textContent === w); return [w, +o, b ? +getComputedStyle(b).opacity : 1]; }""")
    check("answer, a piece while the last one is still getting clear: its words go on from where they were", r[1] > 0.3 and r[2] >= r[1], r)
    pg.wait_for_timeout(500)
    r = pg.evaluate("async () => { piece(' ' + 'מילה '.repeat(300)); await new Promise(r => setTimeout(r, 20)); return (" + LOOK2 + ")(); }")
    check("answer, a piece of 300 words: all of it within 0.4 s", len(r["f"]) == 300 and max(x["end"] for x in r["f"]) <= 400, (len(r["f"]), max(x["end"] for x in r["f"])))
    pg.evaluate("box.stop()")
    pg.wait_for_timeout(40)
    r = pg.evaluate(LOOK2)
    check("answer, a stop in the middle: everything and '(נעצר)' at once", "(נעצר)" in r["text"] and not r["f"], r["f"])
    pg.evaluate("window.piece = null; void box.askHere('שוב')")
    pg.wait_for_function("!!window.piece")
    pg.evaluate("piece('תשובה ראשונה\\n\\n⚠ Gemini הפסיק באמצע')")
    pg.wait_for_timeout(30)
    r = pg.evaluate(LOOK2)
    check("answer, an error line that comes with it shows at once", "הפסיק" in r["text"] and "הפסיק" not in fresh_words(r) and "ראשונה" in fresh_words(r), fresh_words(r))
    check("answer, cut pieces: no script errors", pg.errs == [], pg.errs)
    pg.context.close()
    for why, kw in OFF:
        pg = ask_page(kw=kw)
        r = pg.evaluate("async t => { piece(t); await new Promise(r => setTimeout(r, 20)); const a = document.querySelector('.askp .qa .a'); return [a.innerHTML, a.querySelectorAll('.fresh').length, a.freshT]; }", PIECES[0])
        check(f"answer, {why}: the piece is plain at once, no span and no timer", r[0] == pg.evaluate(PLAIN2, PIECES[0]) and r[1] == 0 and not r[2], r)
        pg.context.close()
    # the same code on the other screens: a running lecture, a saved lecture and its summary; what is saved shows with no motion
    pg = ask_page(path="/", ask=None)
    AT = {"live": ("live", "void liveAskBox.askHere('שאלה')"), "past": ("past", "void pastAskBox.askHere('שאלה')"),
          "summary": ("past", "document.querySelector('#pastSum').hidden = false; void pastAskBox.askHere('סיכום', {task: 'summary', title: 'סיכום', into: document.querySelector('#sumLive'), context: async () => ''})")}
    for where, (v, js) in AT.items():
        pg.evaluate("v => { window.piece = null; show(v); }", v)
        pg.evaluate(js)
        pg.wait_for_function("!!window.piece")
        r = pg.evaluate("async () => { piece('המרצה הסביר את הנושא'); await new Promise(r => setTimeout(r, 20)); return (" + LOOK2 + ")(); }")
        check(f"answer, {where}: the words get clear there too", fresh_words(r) == ["המרצה", "הסביר", "את", "הנושא"] and {x["name"] for x in r["f"]} == {"hv-fresh"}, r["f"])
        pg.evaluate("finish()")
        pg.wait_for_timeout(700)
        check(f"answer, {where}: and it ends plain", not pg.evaluate(LOOK2)["f"])
    n = pg.evaluate("() => { drawPastQa([{q: 'ש', a: 'תשובה שמורה ארוכה', when: ''}]); pastSummary = 'סיכום שמור'; drawSummary(); return [document.querySelectorAll('.fresh').length, document.querySelector('#pastQaList .a').textContent, document.querySelector('#sumText').textContent]; }")
    check("a saved answer and a saved summary show with no motion", n[0] == 0 and "שמורה" in n[1] and "שמור" in n[2], n)
    check("answer, the app: no script errors", pg.errs == [], pg.errs)
    pg.context.close()

    # ---- 3. the axis draws itself when a saved lecture opens ----
    def hms(t):
        return "%d:%02d:%02d" % (t // 3600, t % 3600 // 60, t % 60)

    def lecture_data(f, slides, marks, qa, length=3600):
        ls = [{"t": t, "c": hms(t), "x": "שורה %d" % t} for t in range(0, length, 30)] + [{"t": t, "c": hms(t), "img": "x/%d.jpg" % t} for t in slides] + [{"t": t, "c": hms(t), "x": "[סימון: חשוב]"} for t in marks]
        return {"entry": {"f": f, "title": f, "course": "", "kind": "rec", "lang": "he", "lines": len(ls), "length": hms(length), "when": "2026-12-20 10:00", "marks": len(marks), "shots": len(slides), "slides_at": slides, "marks_at": marks},
                "lines": sorted(ls, key=lambda x: x["t"]), "qa": [{"q": "שאלה %d" % t, "a": "תשובה", "at": hms(t), "when": ""} for t in qa], "summary": ""}

    LECS = {"small": lecture_data("small", [300, 900, 2400], [600, 1500, 3000], [1200, 2000]),
            "big": lecture_data("big", list(range(30, 3530, 35)), list(range(100, 3300, 80)), [1200]),
            "bare": lecture_data("bare", [300], [], [500])}

    def app_page(motion="no-preference", scheme="light", still=False):
        pg = page(motion=motion, scheme=scheme)
        pg.route("**/api/transcript*", lambda route: route.fulfill(status=200, content_type="application/json",
                 body=json.dumps(LECS[urllib.parse.unquote(route.request.url.split("f=")[1].split("&")[0])])))
        pg.route("**/shot*", lambda route: route.fulfill(status=404, body=""))
        if still:
            pg.evaluate("document.documentElement.classList.add('a-still')")
        return pg

    AX = """() => { const h = document.querySelector('#pastAxis'), bar = h.querySelector('.axbar'), end = e => { const a = e.getAnimations()[0], c = a && a.effect.getComputedTiming(); return c ? {name: a.animationName, wait: c.delay, dur: c.duration, end: c.endTime} : null; };
      const op = e => { const s = getComputedStyle(e); return [s.opacity, s.transform]; };
      return {draw: bar.classList.contains('draw'), veil: h.querySelectorAll('.axveil').length, strip: [...h.querySelectorAll('.axveil i')].map(end)[0] || null,
        stars: [...h.querySelectorAll('.bm')].sort((a, b) => parseFloat(a.style.getPropertyValue('--x')) - parseFloat(b.style.getPropertyValue('--x'))).map(end), starsNow: [...h.querySelectorAll('.bm')].map(op),
        qs: [...h.querySelectorAll('.bq')].map(end), qsNow: [...h.querySelectorAll('.bq')].map(op), scale: h.querySelector('.axscale').getAnimations({subtree: true}).length, times: h.querySelector('.axscale').textContent,
        moving: h.getAnimations({subtree: true}).length}; }"""
    OPEN = "async a => { await openPast(...a); return (" + AX + ")(); }"

    def finished(r):
        return not r["draw"] and r["veil"] == 0 and r["moving"] == 0 and all(x == ["1", "none"] for x in r["starsNow"] + r["qsNow"])

    for scheme in ("light", "dark"):
        pg = app_page(scheme=scheme)
        r = pg.evaluate(OPEN, ["small"])
        check(f"axis, {scheme}: the strip opens in 0.6 s, the stars pop after it by their time (0.3 s each), and then the questions (0.2 s)",
              r["draw"] and r["strip"] and r["strip"]["dur"] == 600 and [x["wait"] for x in r["stars"]] == [600, 700, 800] and {x["dur"] for x in r["stars"]} == {300}
              and all(x["wait"] == 1100 and x["dur"] == 200 for x in r["qs"]), r)
        check(f"axis, {scheme}: before their turn the stars and the questions are not seen; the times under it are there and still", all(x[0] == "0" for x in r["starsNow"] + r["qsNow"]) and r["scale"] == 0 and "0:15" in r["times"], r)
        cover = pg.evaluate("() => { const v = document.querySelector('.axveil'), i = v.firstChild; return [getComputedStyle(v).overflow, getComputedStyle(i).backgroundColor, getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('#pastAxis .ticks')).transform]; }")
        check(f"axis, {scheme}: a cover in the page's colour, cut to the strip; the slide lines are not stretched", cover[0] == "hidden" and cover[1] == cover[2] and cover[3] == "none", cover)
        pg.wait_for_timeout(250)
        x = pg.evaluate("() => { const v = document.querySelector('.axveil'); if (!v) return null; const a = v.getBoundingClientRect(), i = v.firstChild.getBoundingClientRect(); return [a.right - i.right, a.width]; }")
        check(f"axis, {scheme}: it opens from the right to the left", x and x[0] > 20, x)
        pg.evaluate("drawPastQa(pastQa)")
        r = pg.evaluate(AX)
        check(f"axis, {scheme}: drawn again in the middle: the finished axis, and it does not start over", finished(r), r)
        pg.evaluate("location.hash = ''")
        pg.wait_for_timeout(200)
        r = pg.evaluate(OPEN, ["big"])
        check(f"axis, {scheme}: 100 slides and 40 marks: everything within 1.3 s, the stars within half a second", len(r["stars"]) == 40 and max(x["end"] for x in r["stars"] + r["qs"]) <= 1301 and r["stars"][-1]["end"] - 600 <= 501, (r["stars"][-1], r["qs"]))
        try:   # (1.3 s; a busy computer may be later)
            pg.wait_for_function("!document.querySelector('.axbar.draw') && !document.querySelector('.axveil')", timeout=6000)
        except Exception:
            pass
        r = pg.evaluate(AX)
        check(f"axis, {scheme}: at the end it is the plain axis", finished(r), r)
        pg.wait_for_timeout(1500)
        pg.evaluate("drawPastAxis()")
        check(f"axis, {scheme}: a later drawing of the same lecture does not move", finished(pg.evaluate(AX)))
        check(f"axis, {scheme}: no script errors", pg.errs == [], pg.errs)
        pg.context.close()
    pg = app_page()
    r = pg.evaluate(OPEN, ["bare"])
    check("axis, a lecture with no marks: the questions come right after the strip", r["qs"][0]["wait"] == 600, r["qs"])
    r = pg.evaluate(OPEN, ["small", 1500])
    check("axis, who came to a moment: ready, no motion", finished(r), r)
    r = pg.evaluate("async () => { pendingQa = 0; await openPast('small'); return (" + AX + ")(); }")
    check("axis, who came to a question: ready, no motion", finished(r), r)
    r = pg.evaluate(OPEN, ["small", None, True])
    check("axis, the same lecture read again after a change: no motion", finished(r), r)
    # a press in the middle opens the right moment; so does the keyboard
    pg.evaluate("openPast('big')")
    pg.wait_for_selector(".axbar.draw")
    bx = pg.evaluate("() => { const r = document.querySelector('#pastAxis .axstrip').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    pg.mouse.click(bx[0] + bx[2] * (1 - 1815 / 3600), bx[1] + bx[3] / 2)
    r = pg.evaluate(AX)
    hit = pg.evaluate("(document.querySelector('#pastLines .hit') || {_x: {}})._x.t")
    check("axis, a press in the middle: the finished axis, and the right moment opens", finished(r) and hit is not None and 1770 <= hit <= 1815, (r["draw"], hit))
    pg.evaluate("openPast('small')")
    pg.wait_for_selector(".axbar.draw")
    pg.evaluate("document.querySelector('#pastAxis .axbar').focus()")
    pg.keyboard.press("ArrowLeft")
    r = pg.evaluate(AX)
    check("axis, the keyboard in the middle: the finished axis, on its first stop", finished(r) and pg.evaluate("document.querySelector('#pastAxis .axbar').getAttribute('aria-valuenow')") == "300", r)
    check("axis, touched in the middle: no script errors", pg.errs == [], pg.errs)
    # home: its axis and the small bands never move
    r = pg.evaluate("() => { const h = document.querySelector('#resAxis'), a = timeAxis(h); a.set({len: 100, slides: [{t: 5}], marks: [50], go() {}}); return h.querySelectorAll('.draw, .axveil').length; }")
    check("axis, home: no motion", r == 0)
    pg.context.close()
    for why, kw in OFF:
        pg = app_page(**kw)
        r = pg.evaluate(OPEN, ["small"])
        check(f"axis, {why}: the finished axis at once", finished(r), r)
        pg.context.close()

    # ---- 4. a new mark lands on the axis ----
    def player(motion="no-preference", scheme="light", still=False, marks=(600, 1200), width=1100):
        """The player with a made-up recording; pg.st["marks"] is what the next look at the server gives."""
        pg = b.new_context(viewport={"width": width, "height": 900}, locale="he-IL", reduced_motion=motion, color_scheme=scheme).new_page()
        pg.errs = []
        pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        pg.st = {"rev": 1, "phase": "done", "note": "", "progress": 100, "complete": True, "slides_done": True, "title": "הקלטה", "duration": 3600, "lang": "he", "ready": [], "resume": None,
                 "transcript": "x", "has_video": True, "plays_video": True, "marks": [{"t": t, "kind": "חשוב"} for t in marks]}
        lines = [{"t": t, "x": "שורה"} for t in range(0, 3600, 60)] + [{"t": 300, "img": "a.jpg"}, {"t": 2000, "img": "b.jpg"}]
        lines.sort(key=lambda x: x["t"])
        pg.route("**/api/state*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(dict(pg.st, **({"lines": lines} if "rev=1" not in r.request.url else {})))))
        for path in ("**/media", "**/shots/*", "**/api/place"):
            pg.route(path, lambda r: r.fulfill(status=204, body=""))
        if still:
            pg.add_init_script("localStorage.setItem('bzm.a11y', JSON.stringify({still: true}))")
        with open(os.path.join(HERE, "System", "Program", "player.html"), encoding="utf-8") as fh:   # (with no recording open the server sends /player home)
            html = fh.read()
        pg.route("**/player", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))
        pg.goto(url + "/player")
        pg.wait_for_selector("#bar .star", state="attached")
        return pg

    # every landing on the player's axis, written down by the page itself as it happens (a look at the server comes every 3 s)
    WATCH = """() => { window.landed = []; new MutationObserver(ms => { for (const m of ms) for (const n of m.addedNodes) if (n.classList && n.classList.contains('burst')) {
        const s = [...document.querySelectorAll('#bar .star')], i = n.querySelectorAll('i'), a = i[0].getAnimations()[0], w = s.filter(x => x.classList.contains('new')), t = w[0].getAnimations()[0];
        landed.push({dots: i.length, hidden: n.getAttribute('aria-hidden'), pe: getComputedStyle(n).pointerEvents, dur: a.effect.getComputedTiming().duration, left: w.map(x => x.style.left), star: [t.animationName, t.effect.getComputedTiming().duration],
          at: Math.abs(i[0].getBoundingClientRect().left - 0 - (document.querySelector('#bar').getBoundingClientRect().left + document.querySelector('#bar').offsetWidth * parseFloat(w[0].style.left) / 100)) < 40,
          bg: getComputedStyle(i[0]).backgroundColor, moving: s.filter(x => x.getAnimations().length).length, all: s.length, wide: document.documentElement.scrollWidth > document.documentElement.clientWidth}); } }).observe(document.querySelector('#bar'), {childList: true}); }"""
    PL = """() => ({stars: [...document.querySelectorAll('#bar .star')].map(x => x.style.left + '|' + x.getAttribute('class') + '|' + getComputedStyle(x).transform), burst: document.querySelectorAll('#bar .burst').length, landed: window.landed || [], moving: document.querySelector('#bar').getAnimations({subtree: true}).length})"""

    for scheme in ("light", "dark"):
        pg = player(scheme=scheme)
        first = pg.evaluate(PL)
        check(f"player, {scheme}: the marks that were here when it opened do not move", len(first["stars"]) == 2 and first["moving"] == 0 and first["burst"] == 0, first)
        pg.evaluate(WATCH)
        pg.st["marks"] = pg.st["marks"] + [{"t": 2700, "kind": "חשוב"}]
        pg.wait_for_function("landed.length", timeout=8000)
        x = pg.evaluate("landed[0]")
        check(f"player, {scheme}: only the new star moves, at the time of the mark", x["left"] == ["75%"] and x["moving"] == 1 and x["all"] == 3 and x["star"] == ["hv-land", 500] and x["at"], x)
        check(f"player, {scheme}: eight dots in the ★ yellow, 0.45 s, not for a screen reader or the mouse", x["dots"] == 8 and x["dur"] == 450 and x["hidden"] == "true" and x["pe"] == "none" and x["bg"] == pg.evaluate(GREEN, "--mark"), x)
        pg.wait_for_timeout(800)
        end = pg.evaluate(PL)
        check(f"player, {scheme}: at the end the dots are gone and it is a plain star", end["burst"] == 0 and end["moving"] == 0 and len(end["stars"]) == 3 and all(q.endswith("%|star|none") for q in end["stars"]), end)
        pg.evaluate("barKey = ''; drawBar()")
        pg.wait_for_timeout(3300)
        check(f"player, {scheme}: drawn again, and looked at again: nothing moves twice", len(pg.evaluate("landed")) == 1 and pg.evaluate(PL)["moving"] == 0)
        check(f"player, {scheme}: no script errors", pg.errs == [], pg.errs)
        pg.context.close()
    pg = player(width=390)
    pg.evaluate(WATCH)
    pg.st["marks"] = pg.st["marks"] + [{"t": 3600, "kind": "חשוב"}]
    pg.wait_for_function("landed.length", timeout=8000)
    check("player, 390 px and a mark at the very end: the dots do not widen the page", not pg.evaluate("landed[0].wide"))
    pg.context.close()
    for why, kw in OFF:
        pg = player(**kw)
        pg.evaluate(WATCH)
        pg.st["marks"] = pg.st["marks"] + [{"t": 2700, "kind": "חשוב"}]
        pg.wait_for_function("document.querySelectorAll('#bar .star').length === 3", timeout=8000)
        r = pg.evaluate(PL)
        check(f"player, {why}: the star is just there, no dots", r["burst"] == 0 and r["landed"] == [] and r["moving"] == 0 and all(q.endswith("|star|none") for q in r["stars"]), r)
        pg.context.close()
    # a saved lecture: the bubble of an answer that has just been saved (through the button "הסבר" of a mark)
    BUB = "() => [...document.querySelectorAll('#pastAxis .bq')].map(x => { const a = x.getAnimations()[0]; return [Math.round(parseFloat(x.style.getPropertyValue('--x'))), x.className, a ? a.animationName + ' ' + a.effect.getComputedTiming().duration : '']; })"
    for why, kw in (("light", {}), ("dark", {"scheme": "dark"})) + OFF:
        pg = app_page(**kw)
        pg.evaluate("openPast('small')")
        pg.wait_for_function("document.querySelectorAll('#pastAxis .bq').length === 2")
        pg.wait_for_timeout(1500)
        pg.evaluate("BZMAsk.setBuiltin(true)")
        pg.evaluate(STREAM)
        pg.evaluate("[...document.querySelectorAll('#pastMkList button')].find(x => x.textContent === 'הסבר').click()")
        pg.wait_for_function("!!window.piece")
        r = pg.evaluate("async () => { piece('הסבר'); finish(); for (let i = 0; i < 50 && document.querySelectorAll('#pastAxis .bq').length < 3; i++) await new Promise(r => setTimeout(r, 10)); return (" + BUB + ")(); }")
        new, old = [x for x in r if x[0] == 17], [x for x in r if x[0] != 17]
        if why in ("light", "dark"):
            check(f"saved lecture, {why}: only the bubble of the new answer pops, at its place", len(new) == 1 and new[0][2] == "hv-pop 500" and len(old) == 2 and all(x[2] == "" for x in old), r)
            pg.wait_for_timeout(700)
            pg.evaluate("drawPastQa(pastQa)")
            r = pg.evaluate(BUB)
            check(f"saved lecture, {why}: at the end it is a plain bubble, and drawing again does not move it", all(x[1:] == ["bq", ""] for x in r), r)
        else:
            check(f"saved lecture, {why}: the bubble is just there", len(r) == 3 and all(x[1:] == ["bq", ""] for x in r), r)
        check(f"saved lecture, {why}: no script errors", pg.errs == [], pg.errs)
        pg.context.close()

    # ---- 5. a first step that is done gets a check ----
    def first_time(motion="no-preference", scheme="light", still=False, key=False, he="missing", gpu=False):
        """The first screen with a made-up state; pg.app is changed by the test and looked at with LOOK5 through the page's own drawing."""
        pg = b.new_context(viewport={"width": 1100, "height": 900}, locale="he-IL", reduced_motion=motion, color_scheme=scheme).new_page()
        pg.errs = []
        pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        pg.app = {"key": key, "he": he, "gpu": gpu}

        def app_route(route):
            try:
                resp = route.fetch()
                d = resp.json()
                d["math"] = dict(d.get("math") or {}, has_key=pg.app["key"], ask=pg.app["key"], cli_ok=False)
                d["models"] = {"he": {"state": pg.app["he"]}, "en": {"state": "missing"}}
                d["gpu"] = {"cards": 1, "libs_ok": False, "state": ""} if pg.app["gpu"] else {"cards": 0}
                d["key_nag"] = False
                route.fulfill(response=resp, body=json.dumps(d))
            except Exception:   # (the page is closing)
                pass
        pg.route("**/api/app*", app_route)
        if still:
            pg.add_init_script("localStorage.setItem('bzm.a11y', JSON.stringify({still: true}))")
        pg.add_init_script("localStorage.setItem('bzm.consent', '1')")
        pg.goto(url + "/")
        pg.wait_for_selector("#hFirst:not([hidden])", timeout=8000)
        pg.evaluate("document.querySelectorAll('.modal').forEach(m => m.hidden = true)")
        return pg

    STEPS = """() => Object.fromEntries(['stKey', 'stModel', 'stGpu', 'stFirst'].map(id => { const li = document.getElementById(id), n = li.querySelector('.hnum'), p = n.querySelector('path'), a = p && p.getAnimations()[0], body = [...li.children].find(x => !x.matches('.hstep') && x.offsetParent), o = body && body.getAnimations()[0];
      return [id, {num: n.textContent, check: !!p, draw: a ? a.animationName + ' ' + a.effect.getComputedTiming().duration : '', dash: p ? getComputedStyle(p).strokeDashoffset : '', bg: getComputedStyle(n).backgroundColor, ink: p ? getComputedStyle(p).stroke : '',
        open: o ? o.animationName + ' ' + o.effect.getComputedTiming().duration : '', cls: li.className, cur: li.getAttribute('aria-current')}]; }))"""
    # the step ends the way it does in the app: the state changes, and the page draws itself
    KEYED = "() => { app.math = Object.assign({}, app.math, {has_key: true, ask: true}); drawSetup(); drawHome(); setupFocus(); }"

    for scheme in ("light", "dark"):
        pg = first_time(scheme=scheme, gpu=True)
        r = pg.evaluate(STEPS)
        check(f"first steps, {scheme}: at the start every step has its number", [r[k]["num"] for k in ("stKey", "stModel", "stGpu", "stFirst")] == ["1", "2", "3", "4"] and not any(x["check"] for x in r.values()), r)
        pg.focus("#setupGo")
        pg.app["key"] = True
        pg.evaluate(KEYED)
        r = pg.evaluate(STEPS)
        k, m = r["stKey"], r["stModel"]
        check(f"first steps, {scheme}: the step is done: a check in place of the number, drawn in 0.35 s, in the ink of the green circle",
              k["check"] and k["num"] == "" and k["draw"] == "hv-draw 350" and k["bg"] == pg.evaluate(GREEN, "--accent") and k["ink"] == pg.evaluate(GREEN, "--accent-ink"), k)
        check(f"first steps, {scheme}: the next step opens and gets clear in 0.25 s, with its number", m["open"] == "ax-in 250" and m["cur"] == "step" and m["num"] == "2" and not m["check"], m)
        check(f"first steps, {scheme}: the line 'מחובר' stays, the keyboard is on the next step, a screen reader hears that the step is done",
              pg.is_visible("#stKeyDone") and pg.evaluate("document.activeElement.id") == "modelGo" and pg.inner_text("#stepSay") == "הצעד הושלם: חיבור לתשובות.", pg.evaluate("[document.activeElement.id, document.querySelector('#stepSay').textContent]"))
        pg.wait_for_timeout(2500)   # (looks at the server come meanwhile)
        pg.evaluate("drawSetup()")
        r = pg.evaluate(STEPS)
        check(f"first steps, {scheme}: at the end the plain look, and drawing again moves nothing", r["stKey"]["check"] and r["stKey"]["draw"] == "" and r["stKey"]["dash"] == "0px" and r["stModel"]["open"] == "" and "opened" not in r["stModel"]["cls"], r)
        pg.click("#modelSkip")
        r = pg.evaluate(STEPS)
        check(f"first steps, {scheme}: a step that was skipped keeps its number, and nothing moves", r["stModel"]["num"] == "2" and not r["stModel"]["check"] and "done" in r["stModel"]["cls"] and r["stGpu"]["cur"] == "step" and r["stGpu"]["open"] == "", r)
        check(f"first steps, {scheme}: no script errors", pg.errs == [], pg.errs)
        pg.context.close()
    pg = first_time(key=True)
    r = pg.evaluate(STEPS)
    check("first steps, a step that was done before the screen opened: the check is there, not drawn", r["stKey"]["check"] and r["stKey"]["draw"] == "" and r["stModel"]["open"] == "" and pg.inner_text("#stepSay") == "", r)
    left = pg.evaluate("() => { app.models.he = {state: 'ready'}; drawSetup(); drawHome(); return [document.querySelector('#hFirst').hidden, document.querySelector('#hDay').hidden]; }")
    check("first steps, the last step: the screen changes at once", left == [True, False], left)
    pg.wait_for_timeout(100)
    check("...and nothing is left waiting to move", pg.evaluate("document.querySelectorAll('.tick.hnum, .opened').length") == 0)
    pg.context.close()
    pg = first_time(he="checking")
    pg.evaluate("() => { app.models.he = {state: 'ready'}; drawSetup(); }")
    r = pg.evaluate(STEPS)
    check("first steps, a model that was here all along and was only being looked for: the check is not drawn", r["stModel"]["check"] and r["stModel"]["draw"] == "", r["stModel"])
    pg.context.close()
    for why, kw in OFF:
        pg = first_time(**kw)
        pg.app["key"] = True
        pg.evaluate(KEYED)
        r = pg.evaluate(STEPS)
        check(f"first steps, {why}: the whole check and the next step at once", r["stKey"]["check"] and r["stKey"]["draw"] == "" and r["stKey"]["dash"] == "0px" and r["stModel"]["open"] == "" and "opened" not in r["stModel"]["cls"], r)
        pg.context.close()

    b.close()

srv.stop() if hasattr(srv, "stop") else None
print("")
print("all passed" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
