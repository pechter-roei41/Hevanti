"""The global shortcuts (Ctrl+Alt+P pause the pictures, Ctrl+Alt+M mark ★, Ctrl+Alt+Q the floating window), without a keyboard (7.12.2026).

- Everywhere: the action of a key runs on its own thread (a slow one cannot stop the listening), a ★ from the keyboard goes through
  App.mark_moment and says what happened, the pause flips and beeps, and the keys written in the guide and the README are the real ones.
- Windows: PauseHotkey really registers its two keys, a WM_HOTKEY message posted to its thread reaches mark / toggle, and stop()
  gives the keys back (they can be registered again). When another program holds the keys (Hevanti itself running), that part
  is skipped and says so.
"""
import os
import re
import sys
import threading
import time
import types

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "System", "Program"))
os.environ.setdefault("BZM_NO_BROWSER", "1")
import tempfile  # noqa: E402

_tmp = tempfile.mkdtemp()
os.environ["BZM_DATA_DIR"] = os.path.join(_tmp, "data")
os.environ["LOCALAPPDATA"] = os.path.join(_tmp, "local")
os.makedirs(os.environ["BZM_DATA_DIR"])
os.makedirs(os.environ["LOCALAPPDATA"])
import live_transcribe as L  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:300]))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


beeps = []
sys.modules["winsound"] = types.SimpleNamespace(Beep=lambda f, d: beeps.append(f))   # (a test makes no sound)
logged = []
L.log = lambda msg: logged.append(str(msg))
L.APP = getattr(L, "APP", None) or L.App()

# 1. the action of a key runs on its own thread: the listening goes on while it works
hk = L.PauseHotkey()
gate, ran_on = threading.Event(), []


def slow_mark():
    ran_on.append(threading.current_thread())
    gate.wait(5)


hk._mark = slow_mark
t0 = time.time()
hk.mark()
back = time.time() - t0
time.sleep(0.2)
check("Ctrl+Alt+M: mark() returns at once, the slow work runs on another thread", back < 0.5 and ran_on and ran_on[0] is not threading.current_thread(), (back, ran_on))
gate.set()

# 2. a ★ from the keyboard goes through App.mark_moment, beeps, and the black window says what happened
hk = L.PauseHotkey()
calls = []
real_mark = L.APP.mark_moment
L.APP.mark_moment = lambda kind: (calls.append(kind), {"ok": True, "kind": "חשוב"})[1]
del logged[:], beeps[:]
hk._mark()
check("a ★ from the keyboard is a mark of the lecture (App.mark_moment)", calls == ["important"], calls)
check("...it beeps, and the black window says it was marked", beeps and any("סומן" in x for x in logged), (beeps, logged))
L.APP.mark_moment = lambda kind: {"ok": False, "error": "אפשר לסמן רגע בהרצאה חיה או בהקלטה שצופים בה."}
del logged[:]
hk._mark()
check("a ★ that was refused: the black window gives the reason (not 'marked')", logged and "אפשר לסמן" in logged[-1] and not any("סומן ★" in x for x in logged), logged)
L.APP.mark_moment = real_mark

# 3. the pause flips both ways, with a low beep for paused and a high one for photographing again
cc = L.capture_control()
cc.set_paused(False)
del beeps[:], logged[:]
hk._toggle()
p1 = cc.paused
hk._toggle()
p2 = cc.paused
check("Ctrl+Alt+P pauses, and pressed again goes on", p1 is True and p2 is False, (p1, p2))
check("...a low beep when paused, a high one when it goes on", len(beeps) == 2 and beeps[0] < beeps[1], beeps)
check("...and the black window says the pictures are paused and back", len(logged) == 2 and "הושהה" in logged[0] and "חזר" in logged[1], logged)

# 4. the keys the student reads are the keys that are registered
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
src = open(os.path.join(ROOT, "System", "Program", "live_transcribe.py"), encoding="utf-8").read()
check("the names of the keys", (L.PAUSE_HOTKEY, L.MARK_HOTKEY, L.MINI_HOTKEY) == ("Ctrl+Alt+P", "Ctrl+Alt+M", "Ctrl+Alt+Q"))
check("the codes registered are P, M and Q with Ctrl+Alt (and no repeat)",
      "RegisterHotKey(None, 0x4856, mods, 0x50)" in src and "RegisterHotKey(None, 0x4857, mods, 0x4D)" in src
      and "0x0001 | 0x0002 | 0x4000, 0x51)" in src and "mods = 0x0001 | 0x0002 | 0x4000" in src)
app_html = open(os.path.join(ROOT, "System", "Program", "app.html"), encoding="utf-8").read()
app_html = re.sub(r"<[^>]+>", "", app_html)   # (the page writes each key in its own <kbd>)
readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
for key in ("Ctrl+Alt+Q", "Ctrl+Alt+M", "Ctrl+Alt+P"):
    check(f"{key} is in the in-app guide and in the README", key in app_html and key in readme)
others = set(re.findall(r"Ctrl\+Alt\+[A-Z]\b", app_html + readme)) - {"Ctrl+Alt+Q", "Ctrl+Alt+M", "Ctrl+Alt+P"}
check("no other Ctrl+Alt key is promised in the guide or the README", not others, others)

# 5. Windows: the real registration, a WM_HOTKEY to the thread, and the keys given back
if os.name != "nt":
    print("SKIP the real registration of the keys (Windows only)")
else:
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32")
    user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    got = []
    hk = L.PauseHotkey()
    hk.mark = lambda: got.append("mark")
    hk.toggle = lambda: got.append("toggle")
    del logged[:]
    hk.start()
    time.sleep(0.6)
    taken = [x for x in logged if "תפוס" in x]
    if len(taken) == 2 or not hk.is_alive():
        print("SKIP the keys are held by another program (is Hevanti running?):", taken)
    else:
        tid = hk.native_id
        user32.PostThreadMessageW(tid, 0x0312, 0x4857, 0)
        user32.PostThreadMessageW(tid, 0x0312, 0x4856, 0)
        end = time.time() + 3
        while time.time() < end and len(got) < 2:
            time.sleep(0.05)
        check("Windows: a Ctrl+Alt+M message reaches mark, a Ctrl+Alt+P message reaches the pause", got == ["mark", "toggle"], got)
        hk.stop()
        hk.join(3)
        check("Windows: stop() ends the listening", not hk.is_alive())
        if not taken:
            mods = 0x0001 | 0x0002 | 0x4000
            again = [user32.RegisterHotKey(None, 0x5A01, mods, 0x50), user32.RegisterHotKey(None, 0x5A02, mods, 0x4D)]
            for hid, ok in zip((0x5A01, 0x5A02), again):
                if ok:
                    user32.UnregisterHotKey(None, hid)
            check("Windows: after stop() the keys are free again (they were given back)", all(again), again)

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.stdout.flush()
os._exit(1 if fails else 0)
