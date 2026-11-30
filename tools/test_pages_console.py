"""Every screen opens with no JavaScript error in the console and no failed request (29.11.2026).
Home in its four states, my courses, a course page, a saved lecture, the guide, every settings tab, /mini, the quick-start window, the player.
A real server on a made-up library, no key, no network (requests to other sites are blocked and not counted).
Needs Playwright and Chromium (or Edge/Chrome; HEVANTI_TEST_CHROMIUM=<path> picks one).   python tools/test_pages_console.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagekit  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("SKIP playwright is not installed")
    sys.exit(0)
L = pagekit.boot()
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:400]))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


WANT = {"course": pagekit.COURSE, "lecture": "חדוא 1 · אורך", "courses": pagekit.COURSE, "home-live": pagekit.COURSE}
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
        for screen in pagekit.SCREENS:
            name = screen[0]
            ctx, pg, log = pagekit.new_page(b, url, 1280, scheme, home_state=screen[2] if screen[1] == "home" else None)
            try:
                pagekit.open_screen(pg, url, screen)
                bad = log["errors"] + log["failed"]
                check(f"{name} ({scheme}): no console error, no failed request", not bad, bad)
                text = pg.evaluate("document.body.innerText")
                want = WANT.get(name, "")
                check(f"{name} ({scheme}): the page drew its content", len(text.strip()) > 5 and want in text, (want, text[:120]))
            except Exception as e:
                check(f"{name} ({scheme}): opened", False, e)
            pg.unroute_all(behavior="ignoreErrors")
            ctx.close()
    b.close()
srv.stop()
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
