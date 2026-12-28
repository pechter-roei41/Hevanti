"""Hevanti's windows on a real Mac screen: the whole program is started with folders of its own, its windows are opened, moved and closed
through the same commands the pages send, and the screen is photographed after each step. Not one of the test_* scripts: it needs a screen.
  python tools/mac_ui_check.py <folder for the pictures>        (tests-mac.yml; about a minute)"""
import os
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "mac-ui")
os.makedirs(OUT, exist_ok=True)
TMP = os.path.realpath(tempfile.mkdtemp())
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), APPDATA=os.path.join(TMP, "roaming"), PYTHONUTF8="1")
for k in ("BZM_NO_BROWSER", "BZM_NO_MAC"):
    os.environ.pop(k, None)
sys.path.insert(0, os.path.join(ROOT, "System", "Program"))
import live_transcribe as L  # noqa: E402
import _parts  # noqa: E402

_parts.whole(L)   # (what is put in L reaches the other files of the program too)
M = L.MAC
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:400]), flush=True)
    if not ok:
        fails.append(name)


def until(fn, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.1)
    return fn()


def js(kind, code):
    """What the page in this window answers."""
    box, done = [], threading.Event()

    def answered(value, error):
        box.append((value, error))
        done.set()
    M.on_main(lambda: M.UI[kind].contentView().evaluateJavaScript_completionHandler_(code, answered))
    done.wait(10)
    return box[0][0] if box and box[0][1] is None else f"no answer: {box}"


def picture(name):
    time.sleep(0.6)
    subprocess.run(["screencapture", "-x", os.path.join(OUT, name + ".png")], timeout=30)


def osa(line):
    r = subprocess.run(["osascript", "-e", line], capture_output=True, text=True, timeout=30)
    return r.stdout.strip() or r.stderr.strip()


def own():
    return [(t, rc) for t, prog, rc in L.visible_windows() if prog == M.OWN]


def command(action, **more):
    return L.APP.command(dict(more, action=action))


def steps():
    for _ in range(4 if os.environ.get("GITHUB_ACTIONS") else 0):   # (questions about the sound and the screen, left from the tests before, cover the windows)
        osa('tell application "System Events" to tell process "UserNotificationCenter" to click button "Don’t Allow" of window 1')
    check("the app opens in a window of its own", until(lambda: M.UI["app"] is not None, 40))
    check("... and draws its page", until(lambda: js("app", "document.readyState") == "complete" and js("app", "document.body.innerText.length") > 50))
    title = until(lambda: next((t for t, _ in own() if L.is_page_title(t)), None))
    check("the window is named like the page, so it can be found", title, own())
    print("     the page can copy:", js("app", "isSecureContext + ' ' + (typeof navigator.clipboard)"), "|", js("app", "navigator.userAgent"))
    picture("1-app")
    button = until(lambda: M.UI.get("button") and M.on_main(lambda: M.UI["button"].win.isVisible()), 20)
    check("the round button is on the screen", button)
    outside = []
    M._open_outside, keep = outside.append, M._open_outside
    js("app", "window.open('https://example.com/x'); 1")
    check("a link to the internet opens outside", until(lambda: outside == ["https://example.com/x"], 5), outside)
    M._open_outside = keep
    # the floating window, over another program
    subprocess.run(["open", "-a", "TextEdit"], timeout=30)
    time.sleep(3)
    front = "tell application \"System Events\" to name of first process whose frontmost is true"
    before = osa(front)
    r = command("toggle_mini")
    check("the floating window opens", r == {"ok": True, "shown": True} and until(M._mini_shown), r)
    check("... with its page", until(lambda: js("mini", "document.readyState") == "complete" and js("mini", "document.body.innerText.length") > 5))
    check("... and the program in front stays in front", osa(front) == before, (before, osa(front)))
    check("... and it takes the keyboard", M.on_main(lambda: M.UI["mini"].isKeyWindow()))
    picture("2-floating")
    rects = [rc for t, prog, rc in L.visible_windows() if prog == M.OWN]
    if M.screen_allowed():
        import numpy as np
        s = M.Screen()
        shot = s.grab(s.monitors[1])
        a = np.frombuffer(shot.bgra, np.uint8).reshape(shot.height, shot.width, 4).copy()
        painted = L.mask_windows(a, s.monitors[1])
        f = M.on_main(lambda: M.UI["mini"].frame())
        k = shot.width / s.monitors[1]["width"]
        x, y = int((f.origin.x + f.size.width / 2) * k), int((M._work_area()[1] - f.origin.y - f.size.height / 2) * k)
        check("in a slide the floating window is grey", painted and (a[y, x, :3] == 128).all(), (a[y, x], rects))
    command("mini_opacity", value=50)
    check("its transparency is set", abs(M.on_main(lambda: M.UI["mini"].alphaValue()) - 0.5) < 0.02)
    command("mini_opacity", value=80)
    r = command("toggle_mini")
    check("it closes", r.get("shown") is False and until(lambda: not M._mini_shown(), 5), r)
    # the shortcuts, pressed as on a keyboard, while another program is in front
    def press(code):
        return osa(f'tell application "System Events" to key code {code} using {{control down, option down}}')
    said = press(M.KEY_Q)
    check("Control+Option+Q opens the floating window", until(M._mini_shown, 6), said)
    press(M.KEY_Q)
    check("... and closes it", until(lambda: not M._mini_shown(), 6))
    keys = L.PauseHotkey()
    did = []
    keys.toggle, keys.mark = lambda: did.append("pause"), lambda: did.append("mark")
    keys.start()
    time.sleep(1)
    press(M.KEY_P)
    press(M.KEY_M)
    check("the pause and the mark keys work during a lecture", until(lambda: did == ["pause", "mark"], 6), did)
    keys.stop()
    keys.join(5)
    press(M.KEY_M)
    time.sleep(1)
    check("... and are given back after it", len(did) == 2 and not keys.is_alive(), did)
    page = js("app", "document.documentElement.innerHTML") or ""
    check("the page names the keys of a Mac", "Control+Option+Q" in page and "Ctrl+Alt" not in page)
    L.APP.mark_n += 1
    picture("3-mark")
    check("the message of a mark is shown", M.on_main(lambda: M.UI["button"].toast.isVisible()))
    # over a full-screen program
    page = os.path.join(TMP, "slide.html")
    with open(page, "w", encoding="utf-8") as f:
        f.write("<!doctype html><meta charset=utf-8><title>Test slide</title><body style='background:#246;color:#fff;font:60px sans-serif'><h1>Test slide</h1>")
    subprocess.run(["open", "-a", "Safari", page], timeout=30)
    time.sleep(6)
    print("     full screen:", osa('tell application "System Events" to keystroke "f" using {control down, command down}'))
    time.sleep(5)
    full = [w for w in L.visible_windows() if w[1] == "Safari"]
    command("show_mini")
    time.sleep(1)
    shown = own()
    area = M.Screen().monitors[1]
    is_full = any(rc[2] - rc[0] >= area["width"] and rc[3] - rc[1] >= area["height"] - 40 for _t, _p, rc in full)
    print("     Safari:", full, "| ours:", shown)
    if is_full:
        check("the floating window and the button are over a full-screen program", any(rc[3] - rc[1] > 300 for _t, rc in shown) and
              any(rc[3] - rc[1] < 120 for _t, rc in shown), shown)
    else:
        print("     NOT CHECKED: Safari did not go to full screen here")
    picture("4-full-screen")
    osa('tell application "System Events" to keystroke "f" using {control down, command down}')
    time.sleep(3)
    subprocess.run(["pkill", "-x", "Safari"])
    subprocess.run(["pkill", "-x", "TextEdit"])
    # the quick start, and the app stepping aside
    r = command("quick_new", minimize_app=True)
    check("the quick start opens, and the floating window closes", r.get("opened") and M.UI["quick"] is not None and until(lambda: not M._mini_shown(), 5), r)
    check("... and the app steps aside", until(lambda: M.on_main(lambda: M.UI["app"].isMiniaturized()), 12))
    picture("5-quick")
    r = command("quick_new", if_closed=True)
    check("a second quick start is not opened", r.get("already") is True, r)
    r = command("quick_open_app")
    check("from the quick start to the app", r.get("reused") and M.UI["quick"] is None and until(lambda: not M.on_main(lambda: M.UI["app"].isMiniaturized()), 5), r)
    M.on_main(lambda: M.UI["app"].performClose_(None))
    time.sleep(2.5)
    check("the app's window is closed, and Hevanti goes on", M.UI["app"] is None and not L.APP.quit_evt.is_set() and M.UI["button"].win.isVisible())
    command("relaunch")
    check("started again: the window comes back", until(lambda: M.UI["app"] is not None))
    log = os.path.join(TMP, "error_log.txt")
    print("     error log:", open(L.ERROR_LOG, encoding="utf-8").read()[-1500:] if os.path.exists(L.ERROR_LOG) else "empty", log and "")


def driver():
    try:
        L.save_settings(consent_ok=True)
        until(lambda: L.APP.url, 30)
        steps()
    except Exception:
        import traceback
        fails.append("the check itself")
        traceback.print_exc()
        picture("error")
    finally:
        L.APP.quit_evt.set()


threading.Timer(170, lambda: (print("FAIL: stuck", flush=True), __import__("faulthandler").dump_traceback(), os._exit(3))).start()
sys.argv = sys.argv[:1]
L.ERROR_LOG = os.path.join(TMP, "error_log.txt")
threading.Thread(target=driver, daemon=True).start()
answer = M.run(L.main)
check("quitting ends the program in order", answer == "closed", answer)
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}", flush=True)
os._exit(1 if fails else 0)
