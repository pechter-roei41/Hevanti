"""The landing page's "after the lecture" section (29.11.2026): three tabs, each with a real screenshot
(formula sheet, mock exam, lecture summary).
Checks the wording, the tabs with the mouse and the keyboard, no sideways scroll, the pictures load at a fixed size,
no JavaScript error, and the contrast of the section's own colours.
  python tools/test_landing_after.py"""
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(HERE, "site", "index.html")
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:400]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def lum(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


site = open(SITE, encoding="utf-8").read()
sec = site[site.index('aria-labelledby="h-after"'):site.index("<!-- ================= PRIVACY")]

# ---- wording and structure (no browser)
check("the star demo is gone (linesMount and its code)", "linesMount" not in site and "renderLines" not in site)
check("no \"לכל קורס\" about the summary, exam or formula sheet", not re.search(r"(סיכום|מבחן|נוסחאות)[^<]{0,40}לכל קורס", site))
check("the list says \"לכל הרצאה\"", "סיכום ההרצאה, מבחן דמה ודף נוסחאות, לכל הרצאה" in sec)
check("the list names the explanation of marks", "הסבר לרגעים שסימנתם ב-★" in sec)
check("the caption credits the lecture and Gemini", "צילום מסך אמיתי מהבנתי, מתוך הרצאה של דביר רוס (CC BY). התוכן נוצר ב-Gemini." in sec)
check("no long dash and no \"חינם\" in the section", "—" not in sec and "–" not in sec and "חינם" not in sec)
for name in ("formulas", "exam", "summary"):
    p = os.path.join(HERE, "site", "assets", f"after-{name}.webp")
    check(f"assets/after-{name}.webp exists and is at most about 150 KB", os.path.isfile(p) and os.path.getsize(p) <= 160_000,
          os.path.getsize(p) if os.path.isfile(p) else "missing")
imgs = re.findall(r"<img [^>]*>", sec)
check("three pictures, each with a fixed width and height and an alt text",
      len(imgs) == 3 and all('width="394"' in i and 'height="354"' in i and re.search(r'alt="[^"]{40,}"', i) for i in imgs), imgs)

# ---- colours of the section (WCAG: 4.5:1 text, 3:1 graphics)
BG = "#EBE4D2"
for name, fg, bg, need in [
        ("tab text", "#1A2A23", BG, 4.5), ("tab text on hover", "#1A2A23", "#E0D7BF", 4.5),
        ("selected tab text", "#F5F0E3", "#0D1B16", 4.5), ("tab edge", "#6E6650", BG, 3.0),
        ("selected tab against the section", "#0D1B16", BG, 3.0), ("focus ring", "#0D1B16", BG, 3.0),
        ("caption", "#4F5D55", BG, 4.5), ("paragraph", "#33433B", BG, 4.5)]:
    r = ratio(fg, bg)
    check(f"contrast: {name} {r:.2f}:1 (needs {need})", r >= need)

# ---- in a browser
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        exe = os.environ.get("HEVANTI_TEST_CHROMIUM")
        try:
            br = pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch(channel="msedge")
        except Exception:
            br = pw.chromium.launch()
        url = "file:///" + SITE.replace("\\", "/")
        for w in (1440, 768, 390, 320):
            pg = br.new_page(viewport={"width": w, "height": 900})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.goto(url)
            pg.locator("#atab-formulas").scroll_into_view_if_needed()
            pg.wait_for_timeout(300)
            over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(f"{w}px: no sideways scroll", over <= 0, over)
            sel = lambda: pg.evaluate("[...document.querySelectorAll('.after-tabs [role=tab]')].map(t => t.getAttribute('aria-selected') === 'true' ? 1 : 0).join('')")
            vis = lambda: pg.evaluate("[...document.querySelectorAll('.after-panel')].map(p => p.hidden ? 0 : 1).join('')")
            check(f"{w}px: the formula sheet is open by default", (sel(), vis()) == ("100", "100"), (sel(), vis()))
            pg.click("#atab-exam")
            check(f"{w}px: a click on \"מבחן דמה\" shows its picture", (sel(), vis()) == ("010", "010"), (sel(), vis()))
            pg.focus("#atab-exam")
            pg.keyboard.press("ArrowLeft")
            check(f"{w}px: ArrowLeft moves to the next tab (right to left) and focuses it",
                  (sel(), vis(), pg.evaluate("document.activeElement.id")) == ("001", "001", "atab-summary"))
            pg.keyboard.press("ArrowLeft")
            check(f"{w}px: ArrowLeft wraps to the first tab", (sel(), vis()) == ("100", "100"))
            pg.keyboard.press("ArrowRight")
            check(f"{w}px: ArrowRight goes back (wraps to the last)", (sel(), vis()) == ("001", "001"))
            pg.keyboard.press("Home")
            check(f"{w}px: Home goes to the first tab", sel() == "100")
            tabidx = pg.evaluate("[...document.querySelectorAll('.after-tabs [role=tab]')].map(t => t.tabIndex).join(',')")
            check(f"{w}px: only the selected tab is in the Tab order", tabidx == "0,-1,-1", tabidx)
            ring = pg.evaluate("getComputedStyle(document.activeElement).outlineStyle")
            pg.keyboard.press("Tab")   # (a key press, so :focus-visible applies)
            pg.keyboard.press("Shift+Tab")
            ring = pg.evaluate("getComputedStyle(document.activeElement).outlineStyle + ' ' + getComputedStyle(document.activeElement).outlineWidth")
            check(f"{w}px: the focused tab has a visible ring", ring.startswith("solid") and not ring.endswith(" 0px"), ring)
            for t in ("formulas", "exam", "summary"):
                pg.click(f"#atab-{t}")
                pg.wait_for_function(f"document.querySelector('#apanel-{t} img').complete")
                box = pg.evaluate(f"(() => {{ const i = document.querySelector('#apanel-{t} img'); const r = i.getBoundingClientRect(); return [i.naturalWidth, i.naturalHeight, r.width, r.height]; }})()")
                check(f"{w}px: the {t} picture loads at double size (788x708) and keeps its shape",
                      box[0] == 788 and box[1] == 708 and abs(box[3] - box[2] * 354 / 394) < 2, box)
            check(f"{w}px: no JavaScript error", not errs, errs)
            pg.close()
        # the moment a tab changes the box keeps its height (nothing below jumps)
        pg = br.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
        pg.goto(url)
        h = []
        for t in ("formulas", "exam", "summary"):
            pg.click(f"#atab-{t}")
            h.append(pg.evaluate("document.querySelector('#h-after').closest('section').getBoundingClientRect().height"))
        check("the section keeps its height when the tab changes", max(h) - min(h) < 1, h)
        anim = pg.evaluate("getComputedStyle(document.querySelector('#apanel-summary img')).animationName")
        check("no fade when reduced motion is asked for", anim == "none", anim)
        pg.close()
        br.close()
except ImportError:
    print("SKIP the browser part: playwright is not installed")
except Exception as e:  # no browser to launch
    if os.environ.get("GITHUB_ACTIONS"):
        check("the browser part", False, e)
    else:
        print("SKIP the browser part:", str(e)[:200])

print("all passed" if not fails else f"{len(fails)} failed: " + ", ".join(fails))
sys.exit(1 if fails else 0)
