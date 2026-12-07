"""What a browser test does when it has no browser.

On a computer with no Playwright or no browser a browser test is skipped (exit 0). In CI on Windows, where the workflow
installs Playwright and Edge is always there, it is a failure: a skip there would look green and test nothing (16.11.2026)."""
import os
import sys


def required():
    return bool(os.environ.get("GITHUB_ACTIONS")) and os.name == "nt"


def missing(what):
    """Print why the browser part cannot run; in CI on Windows that fails the run, elsewhere it is a skip."""
    if required():
        print(f"::error title=no browser::{what}")
        print(f"FAILED: {what}")
        return True
    print(f"SKIP {what}")
    return False


def skip_or_fail(what):
    """For a test that is only a browser test: end the run now."""
    sys.exit(1 if missing(what) else 0)


def quiet_close():
    """A window closed while a route handler still ran left asyncio's "CancelledError" / "Task was destroyed but it is
    pending" on the screen (7.12.2026; every check had passed): before a context closes its routes are taken off, and a
    handler still running (a `route.fetch` to the server) is let finish. A test that holds a request on purpose answers it
    (or aborts it) before it closes, or the close would wait for it."""
    from playwright.sync_api import BrowserContext
    orig = BrowserContext.close
    if getattr(orig, "_quiet", False):
        return

    def close(self, *a, **kw):
        for pg in list(self.pages):
            try:
                pg.unroute_all(behavior="wait")
            except Exception:
                pass
        try:
            self.unroute_all(behavior="wait")
        except Exception:
            pass
        return orig(self, *a, **kw)
    close._quiet = True
    BrowserContext.close = close

    from playwright.sync_api import Browser
    b_orig = Browser.close

    def b_close(self, *a, **kw):   # (a browser closed whole closes its contexts the same way first)
        for ctx in list(self.contexts):
            try:
                ctx.close()
            except Exception:
                pass
        return b_orig(self, *a, **kw)
    Browser.close = b_close
