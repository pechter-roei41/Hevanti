# -*- coding: utf-8 -*-
# הבנתי (Hevanti) - lectures, transcribed live or from a recording
# Copyright (c) 2026 Hevanti. MIT License, see LICENSE.txt
"""A part of live_transcribe.py (the rules for a part: docs/internals.md): which windows on the screen are the AI's or Hevanti's own, and painting them
grey in a picture of the screen."""
import os
import re

from hevanti_base import MAC

# --- the AI's window and Hevanti's own windows are not the lecture ---
# An answer being written in the floating window would look like a "new slide", and the chat would end up in the saved pictures. So the windows of
# the AI apps/sites and of Hevanti that are in view are painted over (grey) before comparing and saving.
# The name has to be a whole part of the title ("Claude", "My chat - Claude", "הבנתי · האפליקציה"), not a word inside it: a lecture
# window called "Claude Shannon - Wikipedia" must not be painted grey (audit 12.11.2026, #9). Copilot, Perplexity, DeepSeek and NotebookLM too.
MASK_TITLE = re.compile(r"(?:^|[-–—|·:]\s*)(?:claude|chatgpt|(?:google\s+)?gemini|(?:google\s+)?ai\s+studio|(?:microsoft\s+)?copilot|perplexity|deepseek|notebooklm|הבנתי)(?:\s*$|\s*[-–—|·:]|\s+(?:and|ועוד)\s+\d)", re.I)   # ("ChatGPT and 2 more pages - Microsoft Edge")
_DIR_MARKS = "".join(chr(c) for c in (0x202a, 0x202b, 0x202c, 0x200e, 0x200f)) + " "   # (the marks Edge puts around a Hebrew title)


def mask_title(title):
    """True when a window's title is an AI app or site, or Hevanti itself."""
    return bool(MASK_TITLE.search(str(title or "").strip(_DIR_MARKS)))
MASK_EXE = {"claude", "chatgpt"}    # the program (claude.exe)
if MAC:
    MASK_EXE.add(MAC.OWN)


def pick_mask_rects(wins):
    """wins: [(title, exe, (left, top, right, bottom))], the top window first. The AI/Hevanti windows that are in
    view - not one whose middle is hidden behind another window that is above it (the lecture in front)."""
    above, out = [], []
    for title, exe, rc in wins:
        l, t, r, b = rc
        if r - l < 40 or b - t < 40:
            continue
        prog = os.path.splitext(os.path.basename(str(exe or "")))[0].lower()
        if prog in MASK_EXE or mask_title(title):
            cx, cy = (l + r) // 2, (t + b) // 2
            if not any(a[0] <= cx < a[2] and a[1] <= cy < a[3] for a in above):
                out.append(rc)
        else:
            above.append(rc)
    return out


def _visible_windows():
    """Windows only: the visible top-level windows with a title, the top one first: (title, exe, rect)."""
    if MAC:
        return MAC.visible_windows()
    import ctypes
    from ctypes import wintypes
    user32, dwm, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("dwmapi"), ctypes.WinDLL("kernel32")
    HWND = wintypes.HWND
    for f, args in ((user32.IsWindowVisible, [HWND]), (user32.IsIconic, [HWND]), (user32.GetWindowTextLengthW, [HWND]),
                    (user32.GetWindowTextW, [HWND, wintypes.LPWSTR, ctypes.c_int]),
                    (user32.GetWindowRect, [HWND, ctypes.POINTER(wintypes.RECT)]),
                    (user32.GetWindowThreadProcessId, [HWND, ctypes.POINTER(wintypes.DWORD)]),
                    (dwm.DwmGetWindowAttribute, [HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]),
                    (k32.OpenProcess, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]),
                    (k32.QueryFullProcessImageNameW, [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]),
                    (k32.CloseHandle, [wintypes.HANDLE])):
        f.argtypes = args
    k32.OpenProcess.restype = wintypes.HANDLE
    out = []

    def exe_of(hwnd):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = k32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ""
        try:
            buf, n = ctypes.create_unicode_buffer(520), wintypes.DWORD(520)
            return os.path.basename(buf.value) if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
        finally:
            k32.CloseHandle(h)

    def each(hwnd, _):
        try:
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            cloaked = ctypes.c_int(0)   # DWMWA_CLOAKED: "visible" but not on the screen (other desktops, suspended apps)
            if dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked)) == 0 and cloaked.value:
                return True
            n = user32.GetWindowTextLengthW(hwnd)
            if n <= 0:
                return True
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            rc = wintypes.RECT()   # DWMWA_EXTENDED_FRAME_BOUNDS: the window as seen, in screen pixels
            if dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rc), ctypes.sizeof(rc)) != 0:
                user32.GetWindowRect(hwnd, ctypes.byref(rc))
            out.append((buf.value, exe_of(hwnd), (rc.left, rc.top, rc.right, rc.bottom)))
        except Exception:
            pass
        return True

    user32.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, HWND, wintypes.LPARAM)(each), 0)
    return out


def mask_windows(arr, area, wins=None):
    """Grey out, in place, the AI/Hevanti windows that are in view inside the grabbed area (BGRA array)."""
    if wins is None:
        if os.name == "nt" or MAC:
            wins = _visible_windows()
        else:
            return False
    h, w = arr.shape[:2]
    sx, sy = w / max(1, area.get("width", w)), h / max(1, area.get("height", h))   # (a screen scaled above 100%: more pixels than points)
    done = False
    for l, t, r, b in pick_mask_rects(wins):
        x0, y0 = max(0, int((l - area["left"]) * sx)), max(0, int((t - area["top"]) * sy))
        x1, y1 = min(w, int((r - area["left"]) * sx)), min(h, int((b - area["top"]) * sy))
        if x1 > x0 and y1 > y0:
            arr[y0:y1, x0:x1, :3] = 128
            done = True
    return done
