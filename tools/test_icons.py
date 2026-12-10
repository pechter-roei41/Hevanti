"""The icon leak of 30.11.2026 (System/Program/live_transcribe.py): _set_icons loaded two icons on every call and never freed
them, until Windows' 10,000 objects per process ceiling stopped the floating button and the screenshots.
  Windows: calls _set_icons 200 times on a test window and checks that the process's GDI/USER object counts stay flat.
  Any OS: checks the source keeps the cache and frees what the floating button draws.
  PYTHONUTF8=1 python tools/test_icons.py"""
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["BZM_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import live_transcribe as L  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)))
    if not ok:
        fails.append(name)


with open(os.path.join(HERE, "System", "Program", "live_transcribe.py"), encoding="utf-8") as f:
    src = f.read()

body = src[src.index("def _set_icons"):src.index("def set_window_icon")]
check("_set_icons loads each icon once (cache) and asks WM_GETICON first", "cache" in body and "0x7F" in body)
check("_set_icons does not load an icon on every call", body.count("LoadImageW(None") == 1 and "if kind not in cache" in body)

for name in ("def draw(alpha=255", "def draw_shadow(", "def show_toast("):
    i = src.index(name)
    part = src[i:i + 3500]
    check(name + ": the DIB section and the DC are checked before the write", "bits.value" in part and part.index("bits.value") < part.index("memmove"))
    check(name + ": everything is freed in a finally", "finally:" in part and part.index("finally:") < part.index("DeleteDC"))

check("the screenshot loop keeps the whole traceback", 'save_error("screenshot loop' in src)

if os.name == "nt":
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32")
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = wintypes.HANDLE
    u.GetGuiResources.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    u.CreateWindowExW.restype = wintypes.HWND
    u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
    hproc = k.GetCurrentProcess()
    hwnd = u.CreateWindowExW(0, "STATIC", "icon test", 0, 0, 0, 10, 10, None, None, None, None)
    check("a test window exists", bool(hwnd))
    L._set_icons(hwnd)   # (the first call may load the two icons)
    gdi0, usr0 = u.GetGuiResources(hproc, 0), u.GetGuiResources(hproc, 1)
    for _ in range(200):
        L._set_icons(hwnd)
    other = u.CreateWindowExW(0, "STATIC", "icon test 2", 0, 0, 0, 10, 10, None, None, None, None)
    for _ in range(200):
        L._set_icons(other)   # a second window shares the same two icons
    gdi1, usr1 = u.GetGuiResources(hproc, 0), u.GetGuiResources(hproc, 1)
    check("GDI objects stay flat over 400 calls", gdi1 - gdi0 <= 2, (gdi0, gdi1))
    check("USER objects stay flat over 400 calls", usr1 - usr0 <= 2, (usr0, usr1))
    u.DestroyWindow(hwnd)
    u.DestroyWindow(other)
else:
    print("SKIP the object count: Windows only (cannot be checked on this system)")

print("all passed" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
