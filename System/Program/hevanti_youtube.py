# -*- coding: utf-8 -*-
# הבנתי (Hevanti) - lectures, transcribed live or from a recording
# Copyright (c) 2026 Hevanti. MIT License, see LICENSE.txt
"""A part of live_transcribe.py (the rules for a part: docs/internals.md): a YouTube video, watched inside Hevanti - which video a link means, the player's
time and its place on the screen, which parts were transcribed and watched for slides, what the AI is told (YtNow) and the lecture's files. The lecture
itself (run_live) and the refusal to download from YouTube (is_youtube) are in live_transcribe.py."""
import collections
import datetime
import json
import os
import re
import threading
import time

try:
    import numpy as np
except Exception:  # lets "uninstall" run even if the install never finished
    np = None

from hevanti_base import lecture_language, NO_COURSE, save_error, SLIDES_NAME
from hevanti_courses import course_dir, hide_file, hms, lecture_txt, lib_rel, read_held, REC_LINE, _remove_quietly, SHOT_RE
from hevanti_mask import _DIR_MARKS
from hevanti_now import LiveNow, NOW_BEFORE_S, write_now_file

# ---------- a YouTube video, watched inside Hevanti ----------
# YouTube's terms don't allow downloading, so the video plays in YouTube's own player (the official embed)
# inside the app, and Hevanti does what it does in a live lecture: transcribes the sound the computer plays
# and photographs the slides - only the player's part of the screen. The page reports the player's time
# every second, so each line and slide gets the VIDEO's time ([00:23:40]), and the AI knows the exact minute.
# What was already transcribed is not done again when you go back; a video can be continued another day.
YT_ID = re.compile(r"[A-Za-z0-9_-]{11}")
YT_STATE = ".youtube.json"   # in the lecture folder: which parts are transcribed, where you stopped
YT_HEAD = re.compile(r"# תמלול סרטון יוטיוב \((עברית|אנגלית)\) - (\S+) \| מזהה: ([A-Za-z0-9_-]{11})")
YT_TITLE = "# כותרת: "


def link_parts(url):
    """urlsplit, and an empty address for text that is not one ("https://[x" raises ValueError)."""
    import urllib.parse
    try:
        return urllib.parse.urlsplit(str(url))
    except ValueError:
        return urllib.parse.urlsplit("")


def youtube_id(url):
    """A YouTube link -> (video id, start second) or (None, 0)."""
    import urllib.parse
    url = str(url or "").strip()
    if not url:
        return None, 0
    if "://" not in url:
        url = "https://" + url
    u = link_parts(url)
    host = (u.hostname or "").lower()
    q = urllib.parse.parse_qs(u.query)
    vid = None
    if host == "youtu.be" or host.endswith(".youtu.be"):
        vid = u.path.strip("/").split("/")[0]
    elif host == "youtube.com" or host.endswith(".youtube.com") or host.endswith("youtube-nocookie.com"):
        if q.get("v"):
            vid = q["v"][0]
        else:
            parts = [p for p in u.path.split("/") if p]
            if len(parts) >= 2 and parts[0] in ("embed", "shorts", "live", "v", "e"):
                vid = parts[1]
    if not vid or not YT_ID.fullmatch(vid):
        return None, 0
    start = 0
    t = (q.get("t") or q.get("start") or [""])[0]
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?", t)
    if t and m:
        start = int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)
    return vid, start


def find_yt_lecture(course, vid):
    """The lecture folder of this video in this course, if it was started before."""
    cdir = course_dir(course)
    try:
        names = os.listdir(cdir)
    except OSError:
        return None
    for n in names:
        d = os.path.join(cdir, n)
        t = lecture_txt(d)
        if not os.path.isfile(t):
            continue
        try:
            with open(t, encoding="utf-8", errors="replace") as f:
                m = YT_HEAD.match(f.readline())
        except OSError:
            continue
        if m and m.group(3) == vid:
            return d
    return None


class Coverage:
    """Which parts of the video (seconds) are already transcribed."""

    def __init__(self, spans=None):
        self.spans = []
        for s in spans or []:
            try:
                self.add(float(s[0]), float(s[1]))
            except (TypeError, ValueError, IndexError):
                pass

    def add(self, a, b):
        if b <= a:
            return
        out = []
        for s, e in self.spans:
            if e < a - 1 or s > b + 1:
                out.append((s, e))
            else:
                a, b = min(a, s), max(b, e)
        out.append((a, b))
        self.spans = sorted(out)

    def covered(self, a, b):
        """Share of [a, b] already transcribed."""
        if b <= a:
            return 0.0
        got = sum(max(0.0, min(b, e) - max(a, s)) for s, e in self.spans)
        return got / (b - a)

    def left(self, a, b):
        """The parts of [a, b] that are not transcribed yet, in order. An overlap of less than JUMP_S is the player's reports being a little
        off, not a part that was heard: cutting there would cut words."""
        out = []
        for s, e in self.spans:
            if min(e, b) - max(s, a) < YtClock.JUMP_S:
                continue
            if s > a:
                out.append((a, s))
            a = min(e, b)
        return out + [(a, b)] if a < b else out

    def total(self):
        return sum(e - s for s, e in self.spans)


class YtClock:
    """The player's time, as the page reports it: wall time -> video time."""
    STALE_S = 12    # no report for this long: we don't know what is playing
    JUMP_S = 1.5    # the place differs by this much from where the video should be: it jumped
    BLINK_S = 1.0   # stopped for less than this (the player loads for a moment) and went on from there: it did not stop

    def __init__(self, start=0.0):
        self.lock = threading.Lock()
        self.anchors = collections.deque(maxlen=3000)   # (wall, pos, playing, rate)
        self.page_at = 0.0
        self.region = None      # the player's rectangle on the screen (physical pixels), or None
        self.full = False       # the video is full screen
        self.visible = False
        self.title = ""
        self.duration = 0.0
        self.version = 0
        self.last_pos = float(start or 0)
        self.on_title = None

    def set(self, d):
        now = time.time()
        title = None
        with self.lock:
            self.page_at = now
            if d.get("closed"):
                self.page_at, self.visible = 0.0, False
                self.anchors.append((now, self.last_pos, False, 1.0))
                self.version += 1
                return
            try:
                pos = max(0.0, float(d.get("pos")))
            except (TypeError, ValueError):
                pos = None
            playing = bool(d.get("playing"))
            try:
                rate = min(4.0, max(0.25, float(d.get("rate") or 1)))
            except (TypeError, ValueError):
                rate = 1.0
            if pos is not None:
                last = self.anchors[-1] if self.anchors else None
                if last is None or last[2] != playing or abs(pos - self.last_pos) >= 1.5 or not playing:
                    self.version += 1
                self.anchors.append((now, pos, playing, rate))
                self.last_pos = pos
            self.visible = bool(d.get("visible", True))
            self.full = bool(d.get("full"))
            self.region = d.get("view") if not self.full else None   # (turned into screen pixels when photographing)
            try:
                self.duration = float(d.get("duration") or self.duration or 0)
            except (TypeError, ValueError):
                pass
            t = str(d.get("title") or "").strip()[:200]
            if t and t != self.title:
                self.title, title = t, t
        if title and self.on_title:
            self.on_title(title)

    def pos_at(self, wall):
        """-> (video seconds, playing) at that moment, or None if the player was not reporting."""
        with self.lock:
            for w, p, playing, rate in reversed(self.anchors):
                if w <= wall + 0.05:
                    if wall - w > self.STALE_S:
                        return None
                    return (p + (wall - w) * rate if playing else p), playing
            return None

    def now(self):
        """(position, playing, page open)."""
        with self.lock:
            alive = time.time() - self.page_at < 75
        m = self.pos_at(time.time())
        if m is None:
            return self.last_pos, False, alive
        return m[0], m[1], alive

    def rate_at(self, wall):
        with self.lock:
            for w, p, playing, rate in reversed(self.anchors):
                if w <= wall + 0.05:
                    return rate
        return 1.0

    def _goes_on(self, x, y):
        """The report y is what is expected after the report x: the same speed, and no jump."""
        if not x[2] and not y[2]:
            return True
        return x[2] == y[2] and x[3] == y[3] and y[0] - x[0] <= self.STALE_S and abs(y[1] - x[1] - (y[0] - x[0]) * x[3]) < self.JUMP_S

    def breaks(self, a, b):
        """The moments between a and b (wall times) at which the video did not simply go on: it stopped, started, jumped or changed its speed."""
        with self.lock:
            rows = [x for x in self.anchors if x[0] < b]
        first = next((i for i in range(len(rows) - 1, -1, -1) if rows[i][0] <= a + 0.05), -1)
        last, rows, out, i = rows[first] if first >= 0 else None, rows[first + 1:], [], 0
        while i < len(rows):
            x = rows[i]
            if last is None or not self._goes_on(last, x):
                again = next((k for k in range(i, len(rows)) if rows[k][2]), None) if last is not None and last[2] and not x[2] else None
                if again is not None and rows[again][0] - x[0] < self.BLINK_S and self._goes_on(last, rows[again]):
                    i, x = again, rows[again]
                else:
                    out.append(x[0])
            last = x
            i += 1
        return out

    def capture_rect(self):
        """Where to photograph: the player's rectangle, the whole screen (full screen), or None (not visible)."""
        with self.lock:
            if time.time() - self.page_at > self.STALE_S or not self.visible:
                return None
            if self.full:
                return "screen"
            view = self.region
        return screen_rect(view)


SOUND_GAP_S = 1.0   # sound that comes this much later than the sound before it ends: nothing was heard between them


def sound_spans(times, t0, sr):
    """The sound that waits, by when it was heard: [(first sample, its time of day)], a new row after every break in which no sound came.
    times: [(first sample, time it arrived)] of its buffers. Until 27.12.2026 the time was counted from the length of the sound alone, so after
    every break shorter than IDLE_FLUSH_S all the times were early by its length. A buffer that is only late (a busy computer: the ones after it
    come at once) is no break, so a row begins only when everything after it is later too."""
    low, rows = float("inf"), []
    for k, t in reversed(times):
        low = min(low, t - k / sr)
        rows.append((k, low))
    out, begun = [(0, t0)], t0
    for k, low in reversed(rows):
        if low - begun > SOUND_GAP_S:
            out.append((k, low + k / sr))
            begun = low
    return out


def heard_at(spans, i, sr):
    """The time of day at which sample i was heard."""
    k, t = [x for x in spans if x[0] <= i][-1]
    return t + (i - k) / sr


def video_parts(clock, cover, spans, end, sr):
    """The pieces of the sound that waits that are the video's and not transcribed yet: [(first sample, end, time of day)]. The sound is cut
    where the video jumped, stopped or changed its speed, so every piece has one place in the video (27.12.2026: a piece with a jump in it was
    lost, or written at the place before the jump)."""
    out = []
    for (k, t), stop in zip(spans, [x[0] for x in spans[1:]] + [end]):
        cuts = sorted({k} | {k + int(np.ceil((b - t) * sr)) for b in clock.breaks(t, t + (stop - k) / sr)})
        cuts = [c for c in cuts if k <= c < stop]
        for c, d in zip(cuts, cuts[1:] + [stop]):
            at = t + (c - k) / sr
            m = clock.pos_at(at)
            if m is None or not m[1]:
                continue   # the video was not playing: this sound is another program's
            rate = clock.rate_at(at)
            a, b = m[0], m[0] + (d - c) / sr * rate
            for x, y in cover.left(a, b):
                first = c + int((x - a) / rate * sr)
                out.append((first, d if y == b else c + int((y - a) / rate * sr), t + (first - k) / sr))
    return out


PAGE_TITLE = "הבנתי · האפליקציה"   # app.html's <title>: the browser window that shows it is named after it


def is_page_title(title):
    """True for the title of a window that shows Hevanti's page. Edge puts a direction mark (U+202B ... U+202C) around a Hebrew title:
    without stripping it no window was found and a YouTube lecture saved no slide at all (found on a real Windows run, 15.11.2026)."""
    # Since the page names each screen ("סרטון יוטיוב: ... · הבנתי", "בית · הבנתי"; 16.11.2026) the title only ENDS with the
    # name: the YouTube screen was not found and no slide was saved (found on a real Windows run, 18.11.2026)
    t = str(title or "").strip(_DIR_MARKS)
    for tail in (" - Microsoft​ Edge",   # (Edge writes its name with a zero-width space)
                  " - Microsoft Edge", " - Edge", " - Google Chrome"):
        if t.endswith(tail):
            t = t[:-len(tail)].strip(_DIR_MARKS)
    return t.startswith(PAGE_TITLE) or t.endswith("· " + PAGE_TITLE.split(" · ")[0])


def _page_windows():
    """Windows: the browser windows showing Hevanti's page, as (left, top, right, bottom) in screen pixels."""
    import ctypes
    from ctypes import wintypes
    user32, dwm = ctypes.WinDLL("user32"), ctypes.WinDLL("dwmapi")
    HWND = wintypes.HWND
    user32.GetWindowTextW.argtypes = [HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.IsWindowVisible.argtypes = user32.IsIconic.argtypes = [HWND]
    dwm.DwmGetWindowAttribute.argtypes = [HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    out = []

    def each(hwnd, _):
        try:
            if user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
                buf = ctypes.create_unicode_buffer(300)
                user32.GetWindowTextW(hwnd, buf, 300)
                if is_page_title(buf.value):
                    rc = wintypes.RECT()   # DWMWA_EXTENDED_FRAME_BOUNDS: always real pixels, on any monitor
                    if dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rc), ctypes.sizeof(rc)) == 0:
                        out.append((rc.left, rc.top, rc.right, rc.bottom))
        except Exception:
            pass
        return True

    user32.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, HWND, wintypes.LPARAM)(each), 0)
    return out


def rect_in_window(v, win):
    """The player's rectangle from the window's real place on the screen. The page is at the bottom of the window,
    centred across it; inside it, a CSS pixel is dpr real pixels. (Correct on any monitor and at any scaling -
    unlike window.screenX, which Windows reports in a mixed scale when the monitors have different scaling.)"""
    l, t, r, b = win
    iw, ih, dpr = float(v["iw"]), float(v["ih"]), min(4.0, max(0.5, float(v.get("dpr") or 1)))
    page_l, page_t = l + max(0.0, (r - l - iw * dpr) / 2), b - ih * dpr
    x, y, w, h = float(v["x"]), float(v["y"]), float(v["w"]), float(v["h"])
    return {"left": int(round(page_l + x * dpr)), "top": int(round(page_t + y * dpr)),
            "width": int(round(w * dpr)), "height": int(round(h * dpr))}


def pick_page_window(v, wins):
    """Of the windows named like Hevanti's page, the one whose real size fits the page's report."""
    try:
        ow, oh = float(v["ow"]), float(v["oh"])
    except (KeyError, TypeError, ValueError):
        return None
    best, err = None, 0.12
    for win in wins:
        w, h = win[2] - win[0], win[3] - win[1]
        if w <= 0 or h <= 0 or ow <= 0 or oh <= 0:
            continue
        e = abs((w / h) / (ow / oh) - 1)   # the same shape (the scale of the monitor is unknown here)
        if e < err:
            best, err = win, e
    return best


def screen_rect(v, wins=None):
    """The page's report about where the player is -> a rectangle on the screen, in the screenshot's coordinates.
    From the browser window's real place (mixed-scale monitors)."""
    if not isinstance(v, dict):
        return None
    try:
        sx, sy = float(v["sx"]), float(v["sy"])
        ow, oh, iw, ih = float(v["ow"]), float(v["oh"]), float(v["iw"]), float(v["ih"])
        x, y, w, h = float(v["x"]), float(v["y"]), float(v["w"]), float(v["h"])
        dpr = min(4.0, max(0.5, float(v.get("dpr") or 1)))
    except (KeyError, TypeError, ValueError):
        return None
    if w < 160 or h < 90:
        return None
    # The whole player must be in view. Scrolled down to the question box, the hidden top of the player is, on the screen, the browser's own
    # bar with its tabs and bookmarks, and it was saved as a slide (new-user test, 24.12.2026). `top`: the page's own bar, which stays on top.
    try:
        top = max(0.0, float(v.get("top") or 0))
    except (TypeError, ValueError):
        top = 0.0
    if x < -2 or y < top - 2 or x + w > iw + 2 or y + h > ih + 2:
        return None
    if wins is None and os.name == "nt":
        try:
            wins = _page_windows()
        except Exception:
            wins = []
    win = pick_page_window(v, wins or [])
    if win is not None:
        return rect_in_window(v, win)
    if os.name == "nt":
        # the page's window was not found: a guess from window.screenX lands beside the player on monitors with
        # different scaling, and photographs Hevanti's own transcript - a "new slide" every few seconds. No picture.
        return None
    border = max(0.0, (ow - iw) / 2)
    top_bar = max(0.0, oh - ih - border)
    left, top = (sx + border + x) * dpr, (sy + top_bar + y) * dpr
    return {"left": int(round(left)), "top": int(round(top)), "width": int(round(w * dpr)), "height": int(round(h * dpr))}


YT_FIRST_LOOK_S = 3   # (the screen is looked at every SCREEN_CHECK_S)


def yt_look(clock, seen, cover, shot_near, last_look):
    """Where to photograph the video - nothing while it is paused (the player's controls appear when the
    mouse is over it - not a new slide), nor in a part already watched for slides. Watching marks the part
    since the last look as watched: a slide that changed in it was seen (and saved) then. A part played while the player could
    not be photographed (scrolled away, another tab) is not marked: its slides are saved when it is played again.
    The beginning: nothing comes before second 0, and the first look is up to YT_FIRST_LOOK_S after it (going back there saved the
    first slide again each time, 27.12.2026).
    `last_look`: [the video's time at the last look, or None]."""
    pos, playing, _alive = clock.now()
    if not playing:
        last_look[0] = None
        return None
    already = seen.covered(max(0.0, pos - 2), pos + 2) > 0.9 or \
        (cover.covered(pos - 2, pos + 2) > 0.9 and shot_near(pos, 20))
    where = None if already else clock.capture_rect()
    if where is None and not already:
        last_look[0] = None
        return None
    before, last_look[0] = last_look[0], pos
    if before is not None and 0 <= pos - before <= 8:
        seen.add(before, pos)
    else:
        seen.add(0.0 if pos <= YT_FIRST_LOOK_S else pos - 0.5, pos + 0.5)
    return where


class YtNow(LiveNow):
    """now_watching.txt (and the page's transcript) while a YouTube video plays in Hevanti. Times are the video's."""

    def __init__(self, transcript_rel, start_dt, clock, url, course="", lines=None, shots=None):
        super().__init__(transcript_rel, start_dt, drafts=False, course=course)
        self.lock = threading.RLock()   # text() runs under the lock and looks up the slide
        self.clock, self.url = clock, url
        self.yt = True
        self.rev = 0
        self.shots = sorted(shots or [])          # (video seconds, path inside הקורסים שלי)
        for t, x in sorted(lines or []):
            self.all.append((t, x))
        self.seen_version = -1

    def add(self, t, text):
        import bisect
        with self.lock:
            bisect.insort(self.all, (t, text))
            self.rev += 1
            self.dirty = True

    def add_shot(self, wall, rel):
        import bisect
        m = self.clock.pos_at(wall)
        pos = m[0] if m else self.clock.last_pos
        with self.lock:
            bisect.insort(self.shots, (pos, rel))
            self.shot = (pos, rel)
        self.add(pos, f"[צילום מסך: {rel}]")
        return pos

    def shot_near(self, pos, within):
        with self.lock:
            return any(abs(t - pos) <= within for t, _ in self.shots)

    def slide_at(self, pos):
        with self.lock:
            best = None
            for t, rel in self.shots:
                if t <= pos + 0.5:
                    best = (t, rel)
            return best

    def text(self):
        pos, playing, alive = self.clock.now()
        title = self.clock.title or "סרטון יוטיוב"
        dur = f" מתוך {hms(self.clock.duration)}" if self.clock.duration else ""
        out = [f"מצב: סרטון יוטיוב - התמלול רץ עכשיו, בנגן של הבנתי ({'אנגלית' if lecture_language() == 'en' else 'עברית'})"
               + (f" | קורס: {self.course}" if self.course and self.course != NO_COURSE else ""),
               f"סרטון: {title} ({self.url})",
               f"אתה כאן: {hms(pos)}{dur} ({'מתנגן' if playing else 'בהשהיה'})" + ("" if alive else " - הנגן סגור"),
               f"עודכן: {datetime.datetime.now():%H:%M:%S}",
               f"תמלול מלא: {self.transcript_rel} (רק החלקים שכבר נוגנו - הבנתי מתמלל תוך כדי צפייה)"]
        sl = self.slide_at(pos)
        if sl:
            out.append(f"השקופית שעל המסך עכשיו: {sl[1]} (מ-{hms(sl[0])})")
        before = [(t, x) for t, x in self.all if pos - NOW_BEFORE_S <= t <= pos + 0.5]
        out += ["", f"מה נאמר ב-{NOW_BEFORE_S // 60} הדקות שלפני המקום שלך:"]
        out += [f"[{hms(t)}] {x}" for t, x in before] or ["(עוד אין כאן תמלול - החלק הזה עוד לא נוגן)"]
        if self.pending_s >= 3 and playing:
            out += ["", f"ממש עכשיו: מה שנאמר ב-{int(self.pending_s)} השניות האחרונות עוד בתמלול."]
        return "\n".join(out)

    def write(self):
        if self.clock.version != self.seen_version:
            self.seen_version = self.clock.version
            with self.lock:
                self.dirty = True
        super().write()

    def finish(self, transcript_rel):
        self.stop_evt.set()
        pos, _, _ = self.clock.now()
        write_now_file(f"מצב: אין כרגע הרצאה חיה ולא צפייה בהקלטה.\n"
                       f"הסרטון האחרון: {self.clock.title or self.url} - נעצר ב-{hms(pos)}. תמלול: {transcript_rel}\n")


def read_yt_lecture(ldir):
    """An existing YouTube lecture -> (lines [(sec, text)], shots [(sec, rel)], coverage, last place, title, watched for slides,
    unread: the transcript is there and could not be read - no lines here does not mean an empty lecture)."""
    lines, shots, title, unread = [], [], "", False
    rel = lib_rel(ldir)
    text = ""
    try:
        text = read_held(lecture_txt(ldir))
    except OSError:
        unread = True
        save_error("read youtube transcript")
    for line in text.split("\n"):
        if line.startswith(YT_TITLE):
            title = line[len(YT_TITLE):].strip()
            continue
        m = REC_LINE.match(line)
        if not m:
            continue
        t = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        x = m.group(4)
        sm = SHOT_RE.match(x)
        if sm:
            r = f"{rel}/{SLIDES_NAME}/{os.path.basename(sm.group(1))}"
            shots.append((t, r))
            lines.append((t, f"[צילום מסך: {r}]"))
        else:
            lines.append((t, x))
    st = {}
    try:
        st = json.loads(read_held(os.path.join(ldir, YT_STATE)) or "{}")
    except OSError:
        save_error("read youtube place")
    except ValueError:
        pass
    cov = Coverage(st.get("covered") if isinstance(st, dict) else None)
    if not cov.spans:  # no state file: assume what has text is done
        for t, x in lines:
            if not x.startswith("[צילום מסך"):
                cov.add(t, t + 8)
    pos = float(st.get("pos") or 0) if isinstance(st, dict) else 0.0
    # the parts already watched for slides (the screen was checked there) - a state from before: what was
    # transcribed and a few seconds around each slide
    seen = Coverage(st.get("seen") if isinstance(st, dict) else None)
    if not seen.spans:
        for a, b in cov.spans:
            seen.add(a, b)
        for t, _rel in shots:
            seen.add(t - 3, t + 3)
    return lines, shots, cov, pos, title, seen, unread


def yt_place(clock):
    """Where the video goes on from the next time. One left in its last 10 seconds (as resume() in player.html) starts over: opened at its end,
    nothing would play."""
    pos = clock.now()[0]
    return 0.0 if clock.duration and pos >= clock.duration - 10 else pos


def save_yt_state(ldir, cov, pos, seen=None):
    """A temporary file, then one replace: Windows does not open a hidden file for writing, so writing over it failed in silence and only the
    first save was kept (26.12.2026)."""
    path = os.path.join(ldir, YT_STATE)
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"covered": [[round(a, 1), round(b, 1)] for a, b in cov.spans], "pos": round(pos, 1),
                       "seen": [[round(a, 1), round(b, 1)] for a, b in (seen.spans if seen else [])]}, f)
        if os.path.exists(path):
            os.chmod(path, 0o666)   # (a read-only file, from a backup, cannot be replaced)
        os.replace(tmp, path)
        hide_file(path)
    except OSError:
        save_error("save youtube place")   # (the place kept before stays; the next save tries again)
        _remove_quietly(tmp)


def tidy_yt_transcript(path):
    """At the end: the lines in the video's order, one header, one title, one end mark."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            rows = f.read().splitlines()
    except OSError:
        return
    head = rows[0] if rows else ""
    title = next((r for r in rows if r.startswith(YT_TITLE)), "")
    body = []
    for i, r in enumerate(rows[1:]):
        m = REC_LINE.match(r)
        if m:
            body.append((int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)), i, r))
    body.sort()
    out = [head] + ([title] if title else []) + [r for _, _, r in body] + [f"# סוף: {datetime.datetime.now():%H:%M}"]
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")
        os.replace(tmp, path)
    except OSError:
        save_error("tidy youtube transcript")


def yt_mark(pos_s, kind):
    """A ★ in a YouTube lecture: (the second of the video, the line for the transcript file, the text) - the line has the video's own time, like
    the other lines of that file, and the course page lists it with what was said just before."""
    import math
    try:
        v = float(pos_s or 0.0)
    except (TypeError, ValueError):
        v = 0.0
    pos = int(max(0.0, v)) if math.isfinite(v) else 0   # (a time that is not a number - infinity, nan, words - is the start of the video, never an error)
    text = f"[סימון: {kind}]"
    return pos, f"[{hms(pos)}] {text}", text
