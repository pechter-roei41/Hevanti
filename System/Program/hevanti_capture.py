# -*- coding: utf-8 -*-
# הבנתי (Hevanti) - lectures, transcribed live or from a recording
# Copyright (c) 2026 Hevanti. MIT License, see LICENSE.txt
"""A part of live_transcribe.py (the rules for a part: docs/internals.md): taking a picture of the screen without making a video on it skip. When to take
one and what to keep is ScreenWatcher's, in live_transcribe.py."""
import ctypes
import os
import sys
import time
from ctypes import POINTER, byref, c_int, c_uint, c_void_p, c_wchar

from hevanti_base import log, save_error

# ---------- smooth screen capture (DXGI Desktop Duplication) ----------
# mss copies the screen with GDI (BitBlt), and while it copies Windows stops drawing the screen: a video on it skips
# 3-4 frames every SCREEN_CHECK_S (measured 8.12.2026 on a 144 Hz laptop: one ~25 ms gap per picture). Desktop
# Duplication reads the picture Windows has already drawn, without holding it up. Pure ctypes (no extra package).
# Anything it cannot do (a picture across two screens, a rotated screen, an HDR format, a laptop where the screen
# belongs to another graphics card than Windows lets us use) falls back to mss for that picture.
SMOOTH_CAPTURE = os.environ.get("LT_SMOOTH_CAPTURE", "1") != "0"   # 0: always mss (to compare, or if a computer misbehaves)

_DX_WAIT_TIMEOUT = 0x887A0027
_DX_ACCESS_LOST = 0x887A0026
_DX_NOT_FOUND = 0x887A0002
# Windows does not share the screen right now (the display went to sleep, the screen is locked, a UAC prompt, a mode
# change): mss for these pictures, and the duplication is tried again later. Found 8.12.2026: a display that turned off
# after 5 idle minutes gave E_ACCESSDENIED, and the screen was marked as one that cannot be duplicated for good.
_DX_BUSY_CODES = {0x80070005, _DX_ACCESS_LOST, 0x887A0028, 0x887A0022}   # access denied, access lost, session disconnected, not available now
DX_RETRY_S = 30   # after Windows refused to start a duplication, the next try is this much later (mss meanwhile)


class DxBusy(OSError):
    """Windows does not share the screen picture right now; it will again (not a failure of the method)."""
_DX_BGRA8 = 87                     # DXGI_FORMAT_B8G8R8A8_UNORM: the only format read here (others: mss)


class _DX_GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]

    def __init__(self, s):
        import uuid
        u = uuid.UUID(s)
        super().__init__(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))


_DX_IID_FACTORY1 = _DX_GUID("770aae78-f26f-4dba-a829-253c83d1b387")
_DX_IID_OUTPUT1 = _DX_GUID("00cddea8-939b-4b83-a340-a685226666cc")
_DX_IID_TEX2D = _DX_GUID("6f15aaf2-d208-4e89-9ab4-489535d34f9c")


class _DX_OUTPUT_DESC(ctypes.Structure):
    _fields_ = [("name", c_wchar * 32), ("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long), ("attached", c_int), ("rotation", c_uint),
                ("monitor", c_void_p)]


class _DX_MODE_DESC(ctypes.Structure):
    _fields_ = [("w", c_uint), ("h", c_uint), ("num", c_uint), ("den", c_uint), ("fmt", c_uint), ("scan", c_uint), ("scale", c_uint)]


class _DX_DUPL_DESC(ctypes.Structure):
    _fields_ = [("mode", _DX_MODE_DESC), ("rotation", c_uint), ("sysmem", c_int)]


class _DX_FRAME_INFO(ctypes.Structure):
    _fields_ = [("present", ctypes.c_int64), ("mouse", ctypes.c_int64), ("frames", c_uint), ("coalesced", c_int),
                ("protected", c_int), ("px", c_int), ("py", c_int), ("pvis", c_int), ("meta", c_uint), ("shape", c_uint)]


class _DX_TEX_DESC(ctypes.Structure):
    _fields_ = [("w", c_uint), ("h", c_uint), ("mips", c_uint), ("arr", c_uint), ("fmt", c_uint), ("count", c_uint), ("quality", c_uint),
                ("usage", c_uint), ("bind", c_uint), ("cpu", c_uint), ("misc", c_uint)]


class _DX_MAPPED(ctypes.Structure):
    _fields_ = [("data", c_void_p), ("pitch", c_uint), ("depth", c_uint)]


def _dx_com(obj, index, *argtypes):
    """Method `index` of the COM object `obj` (a c_void_p), called through its vtable; returns the HRESULT as unsigned."""
    vtbl = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
    fn = ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, *argtypes)(vtbl[index])
    return lambda *a: fn(obj, *a) & 0xFFFFFFFF


def _dx_release(obj):
    if obj:
        try:
            _dx_com(obj, 2)()
        except Exception:
            pass


class DxShot:
    """What ScreenWatcher reads from a picture (the same names as mss's ScreenShot)."""

    def __init__(self, bgra, width, height):
        self.bgra, self.width, self.height = bgra, width, height

    @property
    def size(self):
        return (self.width, self.height)

    @property
    def rgb(self):
        import numpy as np
        a = np.frombuffer(self.bgra, dtype=np.uint8).reshape(self.height, self.width, 4)
        return a[:, :, 2::-1].tobytes()


class _DxOutput:
    """One screen being duplicated: its device, its duplication and the last picture it gave (a screen that did not
    change gives no new picture, so the last one is the answer)."""

    def __init__(self, adapter, output, rect):
        self.rect = rect   # (left, top, right, bottom) in desktop pixels
        self.adapter, self.output = adapter, output
        self.device = self.context = self.dup = self.staging = None
        self.last = None   # numpy (h, w, 4) of the whole screen
        self._open()

    def _open(self):
        try:
            self._open_once()
        except Exception:
            self.close()   # (a device made before the failure is not left behind)
            raise

    def _open_once(self):
        d3d = ctypes.WinDLL("d3d11")
        dev, ctx, lvl = c_void_p(), c_void_p(), c_uint()
        hr = d3d.D3D11CreateDevice(self.adapter, 0, None, 0x20, None, 0, 7, byref(dev), byref(lvl), byref(ctx)) & 0xFFFFFFFF
        if hr:
            raise OSError(f"D3D11CreateDevice {hr:#x}")
        self.device, self.context = dev, ctx
        out1 = c_void_p()
        hr = _dx_com(self.output, 0, POINTER(_DX_GUID), POINTER(c_void_p))(byref(_DX_IID_OUTPUT1), byref(out1))
        if hr:
            raise OSError(f"IDXGIOutput1 {hr:#x}")
        try:
            dup = c_void_p()
            hr = _dx_com(out1, 22, c_void_p, POINTER(c_void_p))(self.device, byref(dup))
            if hr in _DX_BUSY_CODES:
                raise DxBusy(f"DuplicateOutput {hr:#x}")
            if hr:
                raise OSError(f"DuplicateOutput {hr:#x}")
        finally:
            _dx_release(out1)
        self.dup = dup
        desc = _DX_DUPL_DESC()
        _dx_com(self.dup, 7, POINTER(_DX_DUPL_DESC))(byref(desc))
        if desc.rotation not in (0, 1) or desc.mode.fmt != _DX_BGRA8:   # (0 unspecified, 1 identity)
            raise OSError(f"rotation {desc.rotation} format {desc.mode.fmt}")

    def close(self):
        for name in ("staging", "dup", "context", "device"):
            _dx_release(getattr(self, name))
            setattr(self, name, None)

    def frame(self, wait_ms):
        """The whole screen as numpy (h, w, 4) BGRA: a new picture if Windows drew one, else the last one."""
        import numpy as np
        info, res = _DX_FRAME_INFO(), c_void_p()
        hr = _dx_com(self.dup, 8, c_uint, POINTER(_DX_FRAME_INFO), POINTER(c_void_p))(wait_ms, byref(info), byref(res))
        if hr == _DX_WAIT_TIMEOUT:
            return self.last
        if hr in _DX_BUSY_CODES:   # a mode change, the secure desktop (UAC), a full-screen game, the display asleep
            raise DxBusy(f"AcquireNextFrame {hr:#x}")
        if hr:
            raise OSError(f"AcquireNextFrame {hr:#x}")
        try:
            if info.present == 0 and self.last is not None:   # only the mouse moved
                return self.last
            tex = c_void_p()
            if _dx_com(res, 0, POINTER(_DX_GUID), POINTER(c_void_p))(byref(_DX_IID_TEX2D), byref(tex)):
                raise OSError("texture")
            try:
                td = _DX_TEX_DESC()
                _dx_com(tex, 10, POINTER(_DX_TEX_DESC))(byref(td))
                if self.staging is None:
                    sd = _DX_TEX_DESC(td.w, td.h, 1, 1, td.fmt, 1, 0, 3, 0, 0x20000, 0)   # staging, CPU read
                    st = c_void_p()
                    hr = _dx_com(self.device, 5, POINTER(_DX_TEX_DESC), c_void_p, POINTER(c_void_p))(byref(sd), None, byref(st))
                    if hr:
                        raise OSError(f"CreateTexture2D {hr:#x}")
                    self.staging, self.size = st, (td.w, td.h)
                _dx_com(self.context, 47, c_void_p, c_void_p)(self.staging, tex)   # CopyResource
            finally:
                _dx_release(tex)
        finally:
            _dx_release(res)
            _dx_com(self.dup, 14)()   # ReleaseFrame
        m = _DX_MAPPED()
        hr = _dx_com(self.context, 14, c_void_p, c_uint, c_uint, c_uint, POINTER(_DX_MAPPED))(self.staging, 0, 1, 0, byref(m))
        if hr:
            raise OSError(f"Map {hr:#x}")
        try:
            w, h = self.size
            raw = np.ctypeslib.as_array(ctypes.cast(m.data, POINTER(ctypes.c_ubyte)), shape=(h, m.pitch))
            self.last = raw[:, :w * 4].reshape(h, w, 4).copy()
        finally:
            _dx_com(self.context, 15, c_void_p, c_uint)(self.staging, 0)   # Unmap
        return self.last


class SmoothGrab:
    """grab(area) like mss's: area {"left","top","width","height"} in desktop pixels. Desktop Duplication when the
    area is inside one screen it can duplicate; otherwise (or on any failure) mss, for that picture. After
    FAILS failures in a row it stops trying for this lecture and uses mss only (and says so once)."""
    FAILS = 3

    def __init__(self, sct):
        self.sct, self.outputs, self.fails, self.off = sct, [], 0, sys.platform != "win32" or not SMOOTH_CAPTURE
        self.factory, self.adapters = None, []
        self.used = None   # "dxgi" / "mss": what took the last picture (for the log and the tests)
        if not self.off:
            try:
                self._find()
            except Exception:
                self.off = True

    def _find(self):
        dxgi = ctypes.WinDLL("dxgi")
        fac = c_void_p()
        if dxgi.CreateDXGIFactory1(byref(_DX_IID_FACTORY1), byref(fac)) & 0xFFFFFFFF:
            raise OSError("factory")
        self.factory = fac
        i = 0
        while True:
            ad = c_void_p()
            if _dx_com(fac, 12, c_uint, POINTER(c_void_p))(i, byref(ad)) == _DX_NOT_FOUND:
                break
            self.adapters.append(ad)
            j = 0
            while True:
                out = c_void_p()
                if _dx_com(ad, 7, c_uint, POINTER(c_void_p))(j, byref(out)) == _DX_NOT_FOUND:
                    break
                d = _DX_OUTPUT_DESC()
                _dx_com(out, 7, POINTER(_DX_OUTPUT_DESC))(byref(d))
                if d.attached:
                    self.outputs.append({"rect": (d.l, d.t, d.r, d.b), "adapter": ad, "output": out, "dup": None, "bad": False, "retry": 0.0})
                else:
                    _dx_release(out)
                j += 1
            i += 1

    def _dup_for(self, area):
        if not isinstance(area, dict) or area.get("width", 0) <= 0 or area.get("height", 0) <= 0:
            return None, None   # (mss takes a tuple too, and says what is wrong with an empty area)
        l, t = area["left"], area["top"]
        r, b = l + area["width"], t + area["height"]
        for o in self.outputs:
            ol, ot, orr, ob = o["rect"]
            if ol <= l and ot <= t and r <= orr and b <= ob:
                if o["bad"] or time.time() < o["retry"]:
                    return None, None
                if o["dup"] is None:
                    try:
                        o["dup"] = _DxOutput(o["adapter"], o["output"], o["rect"])
                    except DxBusy:
                        o["retry"] = time.time() + DX_RETRY_S   # Windows does not share it now: mss, and again later
                        return None, None
                    except Exception:
                        o["bad"] = True   # this screen cannot be duplicated here (another graphics card, HDR, rotated): mss
                        return None, None
                return o, (l - ol, t - ot, r - ol, b - ot)
        return None, None

    def grab(self, area):
        if not self.off:
            try:
                o, box = self._dup_for(area)
                if o is not None:
                    try:
                        full = o["dup"].frame(0)
                        if full is None:   # the first picture of a new duplication
                            full = o["dup"].frame(250)
                    except DxBusy:   # it stopped sharing (asleep, locked, UAC, a mode change): start it again at the next look
                        o["dup"].close()
                        o["dup"] = None
                        full = None
                    if full is not None:
                        x0, y0, x1, y1 = box
                        part = full[y0:y1, x0:x1]
                        self.fails, self.used = 0, "dxgi"
                        return DxShot(part.tobytes(), x1 - x0, y1 - y0)
            except Exception:
                self.fails += 1
                save_error("smooth capture")
                if self.fails >= self.FAILS:
                    self.off = True
                    self.close()
                    log("צילום המסך עבר לשיטה הרגילה (השיטה החלקה לא עובדת במחשב הזה). אם וידאו על המסך קופץ קצת כל כמה שניות, זה בגלל הצילום.")
        self.used = "mss"
        return self.sct.grab(area)

    def close(self):
        """Let go of everything (the end of the lecture, or the switch to mss)."""
        for o in self.outputs:
            if o["dup"] is not None:
                o["dup"].close()
            _dx_release(o["output"])
        for ad in self.adapters:
            _dx_release(ad)
        _dx_release(self.factory)
        self.outputs, self.adapters, self.factory = [], [], None
