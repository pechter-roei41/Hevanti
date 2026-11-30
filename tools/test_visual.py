"""A picture of every screen (the screens of test_pages_console.py), light and dark, at 1280 and 390 px, compared with the saved ones in
tools/snapshots/ (29.11.2026). More than about 0.5% of the pixels different = a failure; the picture of what was drawn and a picture of the
difference are saved in tools/snapshots/diff/ (CI keeps that folder as a result file). Fixed data, a frozen clock, the fonts of the app, no
animations, no network.
  python tools/test_visual.py            compare
  python tools/test_visual.py --update   write the saved pictures again (after an intended design change: attach the pictures from before
                                         and after to the PR)
Pictures drawn on Windows are not the same as on Linux (fonts are smoothed differently), so the saved ones are made on Linux, in CI only: run
the workflow "snapshots" by hand and take its result file. On other systems this test says SKIP (VISUAL_ANY=1 compares anyway, for looking).
A screen with no saved picture only warns."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagekit  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
    from PIL import Image, ImageChops
except ImportError:
    print("SKIP playwright or pillow is not installed")
    sys.exit(0)
UPDATE = "--update" in sys.argv
SNAP = os.environ.get("VISUAL_DIR") or os.path.join(pagekit.HERE, "tools", "snapshots")
DIFF = os.path.join(SNAP, "diff")
LIMIT = 0.005          # the share of pixels that may differ
CHANNEL = 24           # a pixel is "different" when a colour channel moves by more than this (smoothing of edges is not a change)
if not sys.platform.startswith("linux") and not os.environ.get("VISUAL_ANY"):
    print("SKIP the saved pictures are made on Linux (CI); VISUAL_ANY=1 compares here anyway")
    sys.exit(0)
STILL = "#verTop,#ver{visibility:hidden!important}*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important;scroll-behavior:auto!important}"
L = pagekit.boot()
fails, warns, updated = [], [], 0


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:300]))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def compare(name, png):
    global updated
    saved = os.path.join(SNAP, name + ".png")
    if UPDATE:
        os.makedirs(SNAP, exist_ok=True)
        with open(saved, "wb") as f:
            f.write(png)
        updated += 1
        return
    if not os.path.isfile(saved):
        warns.append(name)
        print("WARN no saved picture: " + name)
        return
    import io
    new = Image.open(io.BytesIO(png)).convert("RGB")
    old = Image.open(saved).convert("RGB")
    if new.size != old.size:
        ok, detail = False, f"the size changed: {old.size} -> {new.size}"
        diff = None
    else:
        d = ImageChops.difference(new, old)
        bands = [b.point(lambda v: 255 if v > CHANNEL else 0) for b in d.split()]
        m = ImageChops.lighter(ImageChops.lighter(bands[0], bands[1]), bands[2])
        n = sum(1 for v in m.getdata() if v)
        share = n / float(new.size[0] * new.size[1])
        ok, detail = share <= LIMIT, f"{share * 100:.2f}% of the pixels differ (the limit is {LIMIT * 100:.1f}%)"
        diff = None if ok else m
    check(name + ": same as the saved picture", ok, detail)
    if not ok:
        os.makedirs(DIFF, exist_ok=True)
        new.save(os.path.join(DIFF, name + ".actual.png"))
        if diff is not None:
            Image.composite(Image.new("RGB", diff.size, (255, 0, 0)), new, diff).save(os.path.join(DIFF, name + ".diff.png"))


L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"   # (no model here: the pages are not on the first-run download step)
srv = L.AppServer()
assert srv.start()
url = srv.url.rstrip("/")
with sync_playwright() as p:
    b = pagekit.launch(p)
    if b is None:
        if os.environ.get("GITHUB_ACTIONS"):
            print("FAIL no browser for Playwright")
            sys.exit(1)
        print("SKIP no browser for Playwright")
        sys.exit(0)
    for scheme in ("light", "dark"):
        for width in (1280, 390):
            for screen in pagekit.SCREENS:
                name = f"{screen[0]}-{scheme}-{width}"
                ctx, pg, log = pagekit.new_page(b, url, width, scheme, home_state=screen[2] if screen[1] == "home" else None)
                try:
                    pagekit.open_screen(pg, url, screen)
                    pg.add_style_tag(content=STILL)
                    pg.evaluate("document.fonts.ready")
                    pg.wait_for_timeout(200)
                    compare(name, pg.screenshot(full_page=True, animations="disabled", caret="hide"))
                except Exception as e:
                    check(name + ": drawn", False, e)
                pg.unroute_all(behavior="ignoreErrors")
                ctx.close()
    b.close()
srv.stop()
if UPDATE:
    print(f"updated {updated} pictures in {SNAP}")
if warns:
    print(f"WARN {len(warns)} screens have no saved picture yet (run the workflow 'snapshots' and commit its pictures)")
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
