"""The smooth screen capture (System/Program/live_transcribe.py, SmoothGrab, 8.12.2026): Desktop Duplication instead of
mss's BitBlt, which stops Windows from drawing for ~25 ms at every look (a video on the screen jumped every 3 s).
The choice between the two is checked on any OS with made-up screens; on Windows one real picture is taken too.
  PYTHONUTF8=1 python tools/test_smooth_capture.py"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("BZM_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import numpy as np  # noqa: E402
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)))
    if not ok:
        fails.append(name)


class FakeMss:
    def __init__(self):
        self.asked = []

    def grab(self, area):
        self.asked.append(area)
        w, h = (area["width"], area["height"]) if isinstance(area, dict) else (area[2] - area[0], area[3] - area[1])
        return L.DxShot(b"\x01\x02\x03\xff" * (w * h), w, h)


SCREEN = np.zeros((100, 200, 4), dtype=np.uint8)
SCREEN[:, :, 0] = np.arange(200)[None, :] % 256          # blue = x
SCREEN[:, :, 1] = np.arange(100)[:, None]                 # green = y
SCREEN[:, :, 3] = 255


class FakeOut:
    made, broken, fail_frames, busy, busy_frames = 0, False, 0, False, 0

    def __init__(self, adapter, output, rect):
        if FakeOut.busy:
            raise L.DxBusy("DuplicateOutput 0x80070005")
        if FakeOut.broken:
            raise OSError("DuplicateOutput 0x887a0004")
        FakeOut.made += 1
        self.rect = rect
        self.closed = False

    def frame(self, wait_ms):
        if FakeOut.busy_frames:
            FakeOut.busy_frames -= 1
            raise L.DxBusy("AcquireNextFrame 0x887a0026")
        if FakeOut.fail_frames:
            FakeOut.fail_frames -= 1
            raise OSError("AcquireNextFrame 0x887a0001")
        return SCREEN

    def close(self):
        self.closed = True


def made(outputs=((0, 0, 200, 100), (200, 0, 400, 100))):
    """A SmoothGrab with made-up screens (no Windows needed)."""
    g = L.SmoothGrab.__new__(L.SmoothGrab)
    g.sct, g.fails, g.off, g.used, g.factory, g.adapters = FakeMss(), 0, False, None, None, []
    g.outputs = [{"rect": r, "adapter": None, "output": None, "dup": None, "bad": False, "retry": 0.0} for r in outputs]
    return g


said = []
L.log = lambda m: said.append(m)
logged = []
L.save_error = lambda where, *a, **k: logged.append(where)
L._DxOutput = FakeOut
L._dx_release = lambda o: None

# 1. inside one screen: Desktop Duplication, cut to the area (the right pixels, not shifted)
g = made()
s = g.grab({"left": 10, "top": 20, "width": 30, "height": 5})
a = np.frombuffer(s.bgra, dtype=np.uint8).reshape(s.height, s.width, 4)
check("an area inside one screen is taken by Desktop Duplication", g.used == "dxgi" and not g.sct.asked, g.used)
check("...cut to the area: its size and its own pixels (x 10-39, y 20-24)",
      s.size == (30, 5) and a[0, 0, 0] == 10 and a[0, -1, 0] == 39 and a[0, 0, 1] == 20 and a[-1, 0, 1] == 24, (s.size, a[0, 0], a[-1, -1]))
check("...the same names as mss's picture (bgra, width, height, size, rgb)",
      len(s.rgb) == 30 * 5 * 3 and s.rgb[:3] == bytes([a[0, 0, 2], a[0, 0, 1], a[0, 0, 0]]))
g.grab({"left": 0, "top": 0, "width": 200, "height": 100})
check("the duplication of a screen is made once and kept", FakeOut.made == 1, FakeOut.made)

# 2. the second screen: its own duplication, with the area's place inside that screen
s = g.grab({"left": 250, "top": 0, "width": 10, "height": 10})
a = np.frombuffer(s.bgra, dtype=np.uint8).reshape(10, 10, 4)
check("an area on the second screen: its own duplication, pixels counted from that screen's corner",
      g.used == "dxgi" and FakeOut.made == 2 and a[0, 0, 0] == 50, (g.used, FakeOut.made, a[0, 0]))

# 3. what Desktop Duplication cannot do goes to mss, for that picture only
g = made()
g.grab({"left": 190, "top": 0, "width": 20, "height": 10})
check("an area across two screens: mss", g.used == "mss" and len(g.sct.asked) == 1, g.used)
g.grab((0, 0, 10, 10))
check("an area that is not {left, top, width, height}: mss", g.used == "mss")
g.grab({"left": 0, "top": 0, "width": 0, "height": 10})
check("an empty area: mss (it says what is wrong)", g.used == "mss")
g.grab({"left": 0, "top": 200, "width": 10, "height": 10})
check("an area on no screen: mss", g.used == "mss")
g.grab({"left": 0, "top": 0, "width": 10, "height": 10})
check("...and the next ordinary area is back on Desktop Duplication", g.used == "dxgi")

# 4. a screen that cannot be duplicated (HDR, rotated, another graphics card): mss for it, every time, tried once
FakeOut.broken, FakeOut.made = True, 0
g = made()
g.grab({"left": 0, "top": 0, "width": 10, "height": 10})
g.grab({"left": 0, "top": 0, "width": 10, "height": 10})
check("a screen that cannot be duplicated: mss, and it is not tried again at every look",
      g.used == "mss" and g.outputs[0]["bad"] and len(g.sct.asked) == 2, (g.used, g.outputs[0]["bad"]))
check("...one screen that cannot is not a failure of the whole method", not g.off and g.fails == 0)
FakeOut.broken = False

# 5. failures: mss for that picture; after FAILS in a row, mss for the rest of the lecture, said once
g, said[:], logged[:] = made(), [], []
FakeOut.fail_frames = 2
g.grab({"left": 0, "top": 0, "width": 10, "height": 10})
check("one failure: that picture comes from mss (no picture is lost)", g.used == "mss" and len(g.sct.asked) == 1 and not g.off)
g.grab({"left": 0, "top": 0, "width": 10, "height": 10})
g.grab({"left": 0, "top": 0, "width": 10, "height": 10})
check("a success in between starts the count again", g.used == "dxgi" and g.fails == 0 and not g.off, (g.used, g.fails))
FakeOut.fail_frames = 99
for _ in range(L.SmoothGrab.FAILS):
    g.grab({"left": 0, "top": 0, "width": 10, "height": 10})
check(f"{L.SmoothGrab.FAILS} failures in a row: mss for the rest of the lecture", g.off and g.used == "mss")
check("...said once in the black window, in Hebrew, with what the student may notice",
      len([m for m in said if "לשיטה הרגילה" in m]) == 1 and "קופץ" in said[0], said)
check("...and every failure is in the error log", logged == ["smooth capture"] * (2 + L.SmoothGrab.FAILS), logged)
asked = len(g.sct.asked)
g.grab({"left": 0, "top": 0, "width": 10, "height": 10})
check("...and it is not tried again", g.used == "mss" and len(g.sct.asked) == asked + 1 and FakeOut.fail_frames == 99 - L.SmoothGrab.FAILS)
FakeOut.fail_frames = 0

# 5b. Windows does not share the screen for a while (the display asleep, locked, UAC): mss meanwhile, tried again later,
#     never counted as a failure (found 8.12.2026: a display off after 5 idle minutes marked the screen as hopeless)
clock = [1000.0]
L.time.time = lambda: clock[0]
g, said[:] = made(), []
FakeOut.busy, FakeOut.made = True, 0
A = {"left": 0, "top": 0, "width": 10, "height": 10}
for _ in range(5):
    g.grab(A)
check("the display asleep when the duplication starts: mss, no failure counted, the screen not given up",
      g.used == "mss" and g.fails == 0 and not g.off and not g.outputs[0]["bad"], (g.used, g.fails, g.off, g.outputs[0]))
check("...and not tried at every look meanwhile (only after DX_RETRY_S)", g.outputs[0]["retry"] == 1000.0 + L.DX_RETRY_S, g.outputs[0]["retry"])
FakeOut.busy = False
clock[0] += L.DX_RETRY_S - 1
g.grab(A)
check("...still mss a moment before the retry", g.used == "mss" and FakeOut.made == 0)
clock[0] += 2
g.grab(A)
check("...the display is back: Desktop Duplication again", g.used == "dxgi" and FakeOut.made == 1, (g.used, FakeOut.made))
FakeOut.busy_frames = 1
d = g.outputs[0]["dup"]
g.grab(A)
check("it stops sharing in the middle (a UAC prompt, a mode change): that picture from mss, the duplication closed",
      g.used == "mss" and d.closed and g.outputs[0]["dup"] is None and g.fails == 0, (g.used, d.closed, g.fails))
g.grab(A)
check("...and at the next look it starts again", g.used == "dxgi" and FakeOut.made == 2, (g.used, FakeOut.made))
check("...nothing said in the black window for any of it", not said, said)
import time as _t  # noqa: E402
L.time.time = _t.time

# 6. close lets go of the duplications
g = made()
g.grab({"left": 0, "top": 0, "width": 10, "height": 10})
d = g.outputs[0]["dup"]
g.close()
check("close: the duplications are closed and nothing is kept", d.closed and g.outputs == [] and g.factory is None)

# 7. switched off, or not Windows: mss only
os.environ["LT_SMOOTH_CAPTURE"] = "0"
import importlib  # noqa: E402
src = _parts.source()
check("LT_SMOOTH_CAPTURE=0 turns it off (for comparing, or a computer where it misbehaves)",
      'SMOOTH_CAPTURE = os.environ.get("LT_SMOOTH_CAPTURE", "1") != "0"' in src and 'or not SMOOTH_CAPTURE' in src)
del os.environ["LT_SMOOTH_CAPTURE"]
real_find, real_on, looked = L.SmoothGrab._find, L.SMOOTH_CAPTURE, []
L.SmoothGrab._find = lambda self: looked.append(1)
try:
    L.SMOOTH_CAPTURE = False
    g = L.SmoothGrab(FakeMss())
    g.grab(A)
    check("...the screens are not even looked for, and the picture comes from mss", g.off and not looked and g.used == "mss", (g.off, looked, g.used))
    L.SMOOTH_CAPTURE = True
    g = L.SmoothGrab(FakeMss())
    check("...and turned on, on Windows, they are", (not g.off and looked == [1]) if sys.platform == "win32" else (g.off and not looked), (g.off, looked))
finally:
    L.SmoothGrab._find, L.SMOOTH_CAPTURE = real_find, real_on
if sys.platform != "win32":
    g = L.SmoothGrab(FakeMss())
    check("not Windows: off, mss only", g.off and g.grab({"left": 0, "top": 0, "width": 4, "height": 4}) is not None and g.used == "mss")

# 8. ScreenWatcher takes its pictures through it (both places), and lets go at the end
body = src[src.index("class ScreenWatcher"):src.index("# ---------- the sound a slow computer could not transcribe")]
check("ScreenWatcher takes every picture through SmoothGrab (none straight from mss)",
      "grab = SmoothGrab(sct)" in body and body.count("grab.grab(") == 2 and "sct.grab(" not in body, body.count("grab.grab("))
check("...and closes it when the lecture ends", "grab.close()" in body)

# 9. Windows: a real picture (the real code, not the fakes)
try:
    import mss
except ImportError:
    mss = None
    print("SKIP the real picture: mss is not installed (pip install mss)")
if sys.platform == "win32" and mss is not None:
    for name in _parts.names():   # (the parts too: they hold the stand-ins from above)
        importlib.reload(sys.modules[name])
    importlib.reload(L)
    used = L.SmoothGrab.grab.__globals__
    check("Windows: the made-up screens are gone, the real code takes the picture", used["_DxOutput"].__name__ == "_DxOutput" and used["_dx_release"].__name__ == "_dx_release", used["_DxOutput"])
    L.log = lambda m: said.append(m)
    with (getattr(mss, "MSS", None) or mss.mss)() as sct:
        mon = sct.monitors[1]
        g = L.SmoothGrab(sct)
        s = g.grab(mon)
        s2 = g.grab(mon)
        check(f"Windows: a picture of the main screen, the screen's size ({g.used})",
              s.size == (mon["width"], mon["height"]) and len(s.bgra) == mon["width"] * mon["height"] * 4, (s.size, g.used))
        print(f"  (taken by: {g.used}; screens found: {[o['rect'] for o in g.outputs]})")
        if g.used == "dxgi":
            a = np.frombuffer(s2.bgra, dtype=np.uint8).reshape(s2.height, s2.width, 4)[:, :, :3].astype(int)
            b = np.frombuffer(sct.grab(mon).bgra, dtype=np.uint8).reshape(s2.height, s2.width, 4)[:, :, :3].astype(int)
            same = float((np.abs(a - b).max(axis=2) <= 2).mean())
            check("Windows: the same picture as mss (most pixels equal; a video may move in between)", same > 0.5, same)
        part = g.grab({"left": mon["left"] + 10, "top": mon["top"] + 10, "width": 64, "height": 32})
        check("Windows: a part of the screen", part.size == (64, 32))
        g.close()

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
