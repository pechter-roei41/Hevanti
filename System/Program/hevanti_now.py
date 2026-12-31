# -*- coding: utf-8 -*-
# הבנתי (Hevanti) - lectures, transcribed live or from a recording
# Copyright (c) 2026 Hevanti. MIT License, see LICENSE.txt
"""A part of live_transcribe.py (the rules for a part: docs/internals.md): now_watching.txt, which tells the AI what is happening at this moment, and a
live lecture's text in it (LiveNow, which also holds what the live screen and the floating window show). hevanti_mcp.py reads the file."""
import collections
import datetime
import os
import threading
import time

from hevanti_base import course_now, LAG_SHOW_S, lecture_language, LIB_DIR, NO_COURSE, save_error

# ---------- now_watching.txt: what is happening right now, for the AI ----------
# One small file the AI reads first, in both modes: a live lecture (the last minutes of
# what was said, a draft of what is being said right now, the newest screenshot) or a
# recording (where you are in it, what was said just before, the slide on the screen).
NOW_FILE = os.path.join(LIB_DIR, "now_watching.txt")
NOW_BEFORE_S = 240        # a recording or a video: what was said in the 4 minutes before your place


def write_now_file(text):
    """Replace now_watching.txt in one step (a reader never sees half a file)."""
    tmp = NOW_FILE + ".tmp"
    try:
        os.makedirs(LIB_DIR, exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text.rstrip("\n") + "\n")
        os.replace(tmp, NOW_FILE)
    except OSError:
        return False  # open in another program right now - the next update writes it
    try:
        course_now(text)
    except Exception:
        save_error("course now")
    return True


class LiveNow(threading.Thread):
    """now_watching.txt during a live lecture."""
    KEEP_S = 300   # the last 5 minutes
    EVERY_S = 3    # rewritten at most this often (the folder is often synced to the cloud)
    BEAT_S = 30    # and at least this often while the lecture runs, even when nobody speaks

    def __init__(self, transcript_rel, start_dt, drafts=False, course=""):
        super().__init__(daemon=True)
        self.transcript_rel, self.start_dt, self.drafts, self.course = transcript_rel, start_dt, drafts, course
        self.lock = threading.Lock()
        self.lines = collections.deque()  # (time, text)
        self.shot = None                   # (time, relative path)
        self.draft = ""
        self.pending_s = 0.0               # sound heard but not transcribed yet (seconds), without what still waits in the queue
        self.block_s = 0.0                 # the length of one buffer of sound (seconds), to count the queue
        self.queue_len = None              # how many buffers wait in the queue (the live loop sets it)
        self.all = []                      # everything since the start (the page shows it)
        self.lag, self.fast, self.ended = 0.0, False, False
        self.load = 0.0                    # seconds of work Whisper needed for each second of the last piece (below 1 keeps up)
        self.lag_show = LAG_SHOW_S         # over this lag the windows say "running late" (the live loop sets it: lag_show_s)
        self.info = {}
        self.dirty = True
        self.stop_evt = threading.Event()

    def add(self, t, text):
        with self.lock:
            self.all.append((t, text))
            self.lines.append((t, text))
            while self.lines and self.lines[0][0] < t - self.KEEP_S:
                self.lines.popleft()
            self.dirty = True

    def add_shot(self, t, rel):
        self.add(t, f"[צילום מסך: {rel}]")
        with self.lock:
            self.shot = (t, rel)

    def set_draft(self, text):
        with self.lock:
            if text != self.draft:
                self.draft, self.dirty = text, True

    quick_on = False   # the quick draft (Zipformer, no GPU) is running in this lecture

    def queued_s(self):
        """Seconds of sound that still wait in the queue: heard, but the loop has not read them (it does not while Whisper works on a piece,
        so on a CPU that is some 10 seconds), so they are neither in the transcript nor in the draft."""
        try:
            return int(self.queue_len()) * self.block_s if self.queue_len else 0.0
        except Exception:
            return 0.0

    def waiting_s(self):
        """Seconds heard and not in the transcript yet: the piece being collected or transcribed, and the queue."""
        return self.pending_s + self.queued_s()

    def missing_note(self):
        """The last seconds - heard, not transcribed yet: the transcript is written in pieces of 10-28 s - are not in what a question gets
        unless a draft covers them. The answer comes at once (transcribing them would make the student wait 8-20 s on a CPU, measured
        5.11.2026), and Gemini is told what may be missing. With a draft (the quick draft, or a GPU's) only the queue is missing, because the
        draft holds what the loop has read; with none, the whole piece too. "" when less than 3 seconds."""
        missing = self.queued_s() if (self.draft or self.quick_on) else self.waiting_s()
        if missing < 3:
            return ""
        return (f"(שימו לב: מה שנאמר ב-{int(missing)} השניות האחרונות עוד לא תומלל, "
                "אז יכול להיות שהמשפט האחרון חסר כאן. אם השאלה עליו, לומר את זה בקצרה.)\n")

    def text(self):
        def clock(t):
            return datetime.datetime.fromtimestamp(t).strftime("%H:%M:%S")
        out = [f"מצב: הרצאה חיה - התמלול רץ עכשיו ({'אנגלית' if lecture_language() == 'en' else 'עברית'})"
               + (f" | קורס: {self.course}" if self.course and self.course != NO_COURSE else ""),
               f"התחילה ב-{self.start_dt:%H:%M} | עכשיו: {datetime.datetime.now():%H:%M:%S}",
               f"תמלול מלא: {self.transcript_rel}"]
        if self.shot:
            out.append(f"צילום המסך האחרון: {self.shot[1]} (מ-{clock(self.shot[0])})")
        else:
            out.append("צילום המסך האחרון: עוד אין")
        out += ["", f"מה נאמר ב-{self.KEEP_S // 60} הדקות האחרונות:"]
        recent = [e for e in self.lines if e[0] >= time.time() - self.KEEP_S]   # (lines are cut by the newest line, not by now: after a break the old ones must not be called "the last 5 minutes" - audit #17)
        out += [f"[{clock(t)}] {x}" for t, x in sorted(recent, key=lambda e: e[0])] or \
            (["(לא נאמר כלום בחמש הדקות האחרונות)"] if self.lines else ["(עוד לא נאמר כלום)"])
        if self.draft:
            out += ["", f"ממש עכשיו (טיוטה, עוד לא סופי): {self.draft}"]
        elif self.waiting_s() >= 3:
            out += ["", f"ממש עכשיו: מה שנאמר ב-{int(self.waiting_s())} השניות האחרונות עוד בתמלול."]
        return "\n".join(out)

    def write(self):
        with self.lock:
            if not self.dirty:
                return
            self.dirty = False
            body = self.text()
        if not write_now_file(body):
            with self.lock:
                self.dirty = True

    def run(self):
        last = time.time()   # when the file was last written
        while not self.stop_evt.wait(self.EVERY_S):
            if time.time() - last >= self.BEAT_S:   # a quiet lecture: still say "alive" (the AI checks how fresh the file is)
                with self.lock:
                    self.dirty = True
            with self.lock:
                due = self.dirty
            self.write()
            if due:
                with self.lock:
                    wrote = not self.dirty
                if wrote:
                    last = time.time()

    def finish(self, transcript_rel):
        self.stop_evt.set()
        write_now_file(f"מצב: אין כרגע הרצאה חיה ולא צפייה בהקלטה.\n"
                       f"ההרצאה האחרונה: {transcript_rel} (הסתיימה ב-{datetime.datetime.now():%H:%M})\n")
