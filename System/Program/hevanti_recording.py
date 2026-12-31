# -*- coding: utf-8 -*-
# הבנתי (Hevanti) - lectures, transcribed live or from a recording
# Copyright (c) 2026 Hevanti. MIT License, see LICENSE.txt
"""A part of live_transcribe.py (the rules for a part: docs/internals.md): the transcript of a recording (Recording) - its parts and which one comes next,
its file and the progress beside it, the same recording opened again, the place of the student, and what the player and the AI are told. The session
(run_recording), the work of the model (transcribe_worker), the slides of the video (VideoSlides) and a new mark (mark_recording) are in live_transcribe.py."""
import datetime
import json
import os
import re
import threading
import time

from hevanti_base import (
    lecture_language, NO_COURSE, PLACE_SAVE_STEP_S, program_version, save_error, SCREEN_ENABLED, SLIDES_NAME, STATE_NAME, TARGET_SR)
from hevanti_connect import _read_json
from hevanti_courses import clean_name, hide_file, hms, lecture_dir, lecture_dirs, lecture_txt, lib_rel, read_held, SHOT_RE
from hevanti_now import NOW_BEFORE_S
from hevanti_sound import find_cut

# ----- the transcript of a recording, built block by block -----
AHEAD_S = 600             # the part you watch is transcribed first, then the next 10 minutes, and only then earlier parts
NOW_AFTER_S = 30          # now_watching.txt: ...and in the 30 seconds right after your place (before it: NOW_BEFORE_S)
MARKS_NAME = "סימונים.json"


def _marks_in(d):
    """The marks in what a marks file holds, or None when it is not a marks file (damaged)."""
    marks = (d.get("marks") or []) if isinstance(d, dict) else None
    if not isinstance(marks, list):
        return None
    return [m for m in marks if isinstance(m, dict) and isinstance(m.get("t"), (int, float))]


def read_marks(lecture_dir):
    return _marks_in(_read_json(os.path.join(lecture_dir, MARKS_NAME))) or []


def transcript_done(path):
    try:
        with open(path, encoding="utf-8") as f:
            return any(line.startswith("# סוף") for line in f)
    except OSError:
        return False


GAP_RE = re.compile(r"\(עוד לא תומלל עד \d")


def read_transcript(path):
    """A finished transcript file -> ([(t, text)], {picture name: t})."""
    says, shots = [], {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"\[(\d+):(\d\d):(\d\d)\] (.*)", line.rstrip("\n"))
            if not m:
                continue
            t = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
            x = m.group(4)
            sm = SHOT_RE.match(x)
            if sm:
                shots[os.path.basename(sm.group(1))] = float(t)
            elif not GAP_RE.match(x):
                says.append((float(t), x))
    return says, shots


def make_blocks(n_samples, size_s, audio16=None):
    """Cut the recording into blocks of about size_s seconds - each cut in a quiet moment."""
    sr, blocks, pos = TARGET_SR, [], 0
    while pos < n_samples:
        left = n_samples - pos
        if left <= size_s * 1.3 * sr:
            cut = left
        elif audio16 is not None:
            cut = find_cut(audio16[pos:pos + int(size_s * sr) + sr], sr, size_s * 0.75, size_s)
        else:
            cut = int(size_s * sr)
        blocks.append((pos / sr, (pos + cut) / sr))
        pos += cut
    return blocks


def transcript_length(path):
    """The length written in a transcript's first line (seconds), or None."""
    try:
        with open(path, encoding="utf-8") as f:
            m = re.search(r"אורך: (\d+):(\d\d):(\d\d)", f.readline())
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) if m else None
    except OSError:
        return None


def find_recording(stem, duration):
    """This recording, already in some course (opened before): (course, folder name) or None."""
    for course, name, d in lecture_dirs():
        if name != stem and not re.fullmatch(re.escape(stem) + r" \(\d+\)", name):
            continue
        length = transcript_length(lecture_txt(d))
        if length is not None and duration > 0 and abs(length - int(duration)) <= 2:
            return course, name
    return None


def free_stem(course, stem, duration):
    """(course, folder) for this recording. Opened before -> the same folder (in whatever course it is now).
    Another recording with the same name (two courses can both have "Lecture 1.mp4") gets "(2)", "(3)"..."""
    found = find_recording(stem, duration)
    if found:
        return found
    for n in range(1, 100):
        cand = stem if n == 1 else f"{stem} ({n})"
        d = lecture_dir(course, cand)
        if not os.path.exists(d):
            return course, cand
        length = transcript_length(lecture_txt(d))
        if length is not None and (duration <= 0 or abs(length - int(duration)) <= 2):
            return course, cand
    return course, stem


class Recording:
    """One recording: its transcript (built in blocks, the part you watch first), slides, and where you are."""

    def __init__(self, media, duration, course=""):
        self.media = media
        self.duration = float(duration or 0)
        self.course, self.stem = free_stem(clean_name(course, NO_COURSE), clean_name(media.title, "הקלטה"),
                                           self.duration)
        self.dir = lecture_dir(self.course, self.stem)
        self.out_name = self.stem + ".txt"
        self.out_path = os.path.join(self.dir, self.out_name)
        self.rel_dir = lib_rel(self.dir)
        self.rel_transcript = self.rel_dir + "/" + self.out_name
        self.shots_dir = os.path.join(self.dir, SLIDES_NAME)
        self.rel_shots = self.rel_dir + "/" + SLIDES_NAME
        self.cache_path = os.path.join(self.dir, STATE_NAME)
        self.lock = threading.RLock()
        self.save_lock = threading.Lock()  # one save at a time (the worker, the slides and the window all save)
        self.blocks, self.done, self.busy = [], set(), set()
        self.says = {}            # block -> [(t, text)], also while it is being transcribed
        self.shots = {}           # picture file name -> t
        self.slides_done = media.video is None or not SCREEN_ENABLED
        self.marks = None         # the student's marks (★ / ?), read from the lecture's folder at the first look
        self.rev = 1              # grows whenever something new is ready (the page asks for it)
        self.phase, self.note, self.error = "start", "", None
        self.model_desc = ""
        self.pos, self.playing, self.page_at, self.resume_at = None, False, 0.0, None
        self.media_error = None
        self.saved_at = 0.0
        self.changed = False      # new text or slides since the last save (a finished transcript is never rewritten)
        self.place_changed = False  # you moved - the place is kept for next time
        self.saved_pos = None       # the place written in .state.json (a place is kept when it is PLACE_SAVE_STEP_S away from it)
        self.left_at = None         # when the player page said it was left (pagehide); cleared when it reports again
        self.closed = False
        self.unread = False         # what was kept from before is there and could not be read: it is put aside, never written over
        self.save_failed = False    # the last save did not reach the disk (logged once, not at every try)

    # --- what is ready ---
    def complete(self):
        with self.lock:
            return bool(self.blocks) and len(self.done) == len(self.blocks)

    def finished(self):
        return self.complete() and self.slides_done

    def progress(self):
        with self.lock:
            if not self.blocks:
                return 0
            total = self.blocks[-1][1] or 1
            got = sum(e - s for i, (s, e) in enumerate(self.blocks) if i in self.done)
            return min(100, int(100 * got / total))

    def ready_ranges(self):
        with self.lock:
            out = []
            for i, (s, e) in enumerate(self.blocks):
                if i in self.done:
                    if out and abs(out[-1][1] - s) < 0.01:
                        out[-1][1] = e
                    else:
                        out.append([s, e])
            return out

    def items(self):
        """Everything in time order: (t, kind, value) - 'say' text, 'shot' picture, 'gap' end of a missing part."""
        with self.lock:
            out, gap = [], None
            for i, (s, e) in enumerate(self.blocks):
                lines = self.says.get(i, [])
                if lines and gap is not None:
                    out.append(gap)
                    gap = None
                out += [(t, "say", x) for t, x in lines]
                if i not in self.done:
                    if gap is not None and not lines:
                        gap = (gap[0], "gap", e)  # one note for neighbouring parts that are not ready
                    else:
                        if gap is not None:
                            out.append(gap)
                        gap = (lines[-1][0] + 0.01 if lines else s, "gap", e)
                elif gap is not None:
                    out.append(gap)
                    gap = None
            if gap is not None:
                out.append(gap)
            out += [(t, "shot", name) for name, t in self.shots.items()]
        order = {"say": 0, "gap": 1, "shot": 2}
        out.sort(key=lambda x: (x[0], order[x[1]]))
        return out

    # --- the transcript file + progress kept for next time ---
    def transcript_text(self):
        head = [f"# תמלול הקלטה ({'אנגלית' if lecture_language() == 'en' else 'עברית'}) - {self.stem} | אורך: {hms(self.duration)} | "
                f"גרסה: {program_version()} | מודל: {self.model_desc or '-'}"]
        if not self.complete():
            head.append(f"# בעבודה: {self.progress()}% מוכן. חלקים שעוד לא תומללו מסומנים \"(עוד לא תומלל)\".")
        lines = []
        for t, kind, v in self.items():
            if kind == "say":
                lines.append(f"[{hms(t)}] {v}")
            elif kind == "shot":
                lines.append(f"[{hms(t)}] [צילום מסך: {SLIDES_NAME}/{v}]")
            else:
                lines.append(f"[{hms(t)}] (עוד לא תומלל עד {hms(v)})")
        tail = [f"# סוף - {len(self.shots)} צילומי מסך"] if self.finished() else []
        return "\n".join(head + lines + tail) + "\n"

    def save(self, force=False, tries=1):
        """tries: the last save of a recording is tried again for a moment when a file is held (an antivirus, OneDrive); any other is
        tried again by the next save."""
        for attempt in range(tries):
            if attempt:
                time.sleep(0.4)
            with self.save_lock:
                if self._save(force):
                    return

    def _put_aside(self):
        """Files from before that could not be read (restore) are renamed before the first save, so nothing is written over them."""
        for p, name in ((self.cache_path, "state"), (self.out_path, "transcript")):   # (the progress first: it holds all the text)
            if os.path.exists(p):
                old = os.path.join(self.dir, f".{name}.old-{int(time.time())}{os.path.splitext(p)[1]}")
                os.replace(p, old)
                hide_file(old)
        self.unread = False

    def _save_failed(self):
        if not self.save_failed:
            self.save_failed = True
            save_error("save recording")

    def _save(self, force):
        """-> False when something is still not on the disk (it stays marked, so the next save writes it)."""
        with self.lock:
            if not self.blocks or not (self.changed or self.place_changed) or \
                    (not force and time.time() - self.saved_at < 2):
                return True
            if self.unread:
                try:
                    self._put_aside()
                except OSError:
                    self.saved_at = time.time()
                    self._save_failed()
                    return False
            text = self.transcript_text() if self.changed else None
            self.saved_at, self.changed, self.place_changed = time.time(), False, False
            data = {"v": 2, "audio": os.path.abspath(self.media.audio), "path": os.path.abspath(self.media.path),
                    "video": os.path.abspath(self.media.video) if self.media.video else None,
                    "title": self.media.title, "duration": self.duration, "lang": lecture_language(),
                    "blocks": self.blocks, "done": sorted(self.done),
                    "says": {str(i): self.says.get(i, []) for i in sorted(self.done)},
                    "shots": self.shots, "slides_done": self.slides_done, "pos": self.pos,
                    "model": self.model_desc}
        ok = True
        if text is not None:
            try:
                os.makedirs(self.dir, exist_ok=True)
                tmp = self.out_path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(text)
                os.replace(tmp, self.out_path)
            except OSError:
                ok = False
                self._save_failed()
                with self.lock:
                    self.changed = True  # open in another program right now - the next save writes it
        try:
            os.makedirs(self.dir, exist_ok=True)
            tmp = self.cache_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            os.replace(tmp, self.cache_path)
            hide_file(self.cache_path)
            with self.lock:
                self.saved_pos = data["pos"]
        except OSError:
            ok = False
            self._save_failed()
            with self.lock:
                self.place_changed = True   # (the next save writes it)
        if ok:
            self.save_failed = False
        return ok

    def restore(self):
        """A finished transcript, or one that stopped in the middle -> 'done' / 'resumed' / None (start fresh; `unread` says that there is
        something from before that could not be read)."""
        self.unread, state = False, ""
        try:
            state = read_held(self.cache_path)
        except OSError:
            self.unread = True
            save_error("read recording progress")
        try:
            read_held(self.out_path)   # (transcript_done and read_transcript try once)
        except OSError:
            self.unread = True
            save_error("read recording transcript")
        if transcript_done(self.out_path):
            try:
                says, shots = read_transcript(self.out_path)
            except OSError:
                self.unread = True
                return None
            with self.lock:
                end = max(self.duration, says[-1][0] + 1 if says else 1.0)
                self.blocks, self.done = [(0.0, end)], {0}
                self.says, self.shots, self.slides_done = {0: says}, shots, True
                self.phase = "done"
            self.unread = False   # (the whole text was read: only the place may be missing)
            self._load_place()
            return "done"
        try:
            d = json.loads(state)
        except ValueError:
            return None
        if not isinstance(d, dict):   # (damaged)
            return None
        cached = float(d.get("duration") or 0)
        if self.duration <= 0:  # some files do not say how long they are
            self.duration = cached
        if d.get("lang") != lecture_language() or abs(cached - self.duration) > 1.5 or not d.get("blocks"):
            return None
        with self.lock:
            self.blocks = [tuple(b) for b in d["blocks"]]
            self.done = set(int(i) for i in d.get("done", []))
            self.says = {int(i): [tuple(x) for x in v] for i, v in d.get("says", {}).items()}
            self.shots = {k: float(v) for k, v in d.get("shots", {}).items()}
            self.slides_done = bool(d.get("slides_done")) or self.slides_done
            self.model_desc = d.get("model") or ""
            if d.get("pos") is not None:
                self.resume_at = float(d["pos"])
        self.unread = False   # (the progress holds all the text that was ready)
        return "resumed"

    def _load_place(self):
        try:
            with open(self.cache_path, encoding="utf-8") as f:
                p = json.load(f).get("pos")
            if p is not None:
                self.resume_at = float(p)
        except (OSError, ValueError, AttributeError):
            pass

    # --- the block worker ---
    def claim_block(self):
        """The next block to transcribe: where you are watching, then the next minutes, then the rest in order."""
        with self.lock:
            todo = [i for i in range(len(self.blocks)) if i not in self.done and i not in self.busy]
            if not todo:
                return None
            pick = todo[0]
            pos = self.pos if (self.pos is not None and time.time() - self.page_at < 60) else None
            if pos is not None:
                for i in todo:
                    s, e = self.blocks[i]
                    if e > pos - 5:
                        if s <= pos + AHEAD_S:
                            pick = i
                        break
            self.busy.add(pick)
            self.says[pick] = []
            self.rev += 1
            return pick

    def text_before(self, i):
        with self.lock:
            return " ".join(x for _, x in self.says.get(i - 1, [])) if (i - 1) in self.done else ""

    def add_say(self, i, t, text):
        with self.lock:
            self.says.setdefault(i, []).append((t, text))
            self.rev += 1
            self.changed = True

    def block_done(self, i):
        with self.lock:
            self.busy.discard(i)
            self.done.add(i)
            self.rev += 1
            self.changed = True
        self.save(force=True)

    def clear_block(self, i):
        with self.lock:
            self.says[i] = []
            self.rev += 1
            self.changed = True

    def release_block(self, i):
        with self.lock:
            self.busy.discard(i)

    def add_shot(self, t, name):
        with self.lock:
            self.shots[name] = t
            self.rev += 1
            self.changed = True
        self.save()

    def set_slides_done(self):
        with self.lock:
            self.slides_done = True
            self.rev += 1
            self.changed = True
        self.save(force=True)

    def set_phase(self, phase, note=""):
        with self.lock:
            self.phase, self.note = phase, note

    # --- where you are (the page reports it) ---
    def set_place(self, d):
        with self.lock:
            self.page_at = time.time()
            if d.get("closed"):
                self.page_at = 0.0
                self.left_at = time.time()
            elif "pos" in d:
                self.left_at = None   # (the player is open again: a reload, or back from home)
            if d.get("pos") is not None:
                try:
                    p = max(0.0, float(d["pos"]))
                    # (compared with the place last SAVED: the page reports every second, so a place compared with the last report
                    # never moved 5 s and playing was never kept - only a jump was; 10.12.2026)
                    if self.saved_pos is None or abs(p - self.saved_pos) >= PLACE_SAVE_STEP_S:
                        self.place_changed = True
                    self.pos = p
                    if d.get("closed"):
                        self.resume_at = p   # the player page opened again in this session (back from home) goes on from here
                        if p != self.saved_pos:
                            self.place_changed = True   # (the exact place is kept when the player is left, not only one 5 s away)
                except (TypeError, ValueError):
                    pass
            if "paused" in d:
                self.playing = not d["paused"] and not d.get("ended")
            if d.get("error"):
                self.media_error = str(d["error"])[:200]
            keep = d.get("closed") and self.place_changed
        if keep:   # the player was left (home, another screen, the window closed): the place is written now
            self.save(force=True)

    def page_alive(self):
        # a paused page in a background tab may check in only once a minute (browser power saving)
        return time.time() - self.page_at < 75

    def state(self, rev):
        """What the page shows (all the lines only when something changed since `rev`)."""
        with self.lock:
            st = {"rev": self.rev, "phase": self.phase, "note": self.note, "progress": self.progress(),
                  "complete": self.complete(), "slides_done": self.slides_done, "title": self.stem,
                  "duration": self.duration, "lang": lecture_language(), "ready": self.ready_ranges(), "resume": self.resume_at,
                  "transcript": self.rel_transcript, "has_video": self.media.video is not None,
                  "plays_video": self.media.path == self.media.video}
            if self.marks is None:
                self.marks = read_marks(self.dir)
            st["marks"] = list(self.marks)   # the moments the student marked (★ / ?), shown on the transcript
            if rev != self.rev:
                lines = []
                for t, kind, v in self.items():
                    if kind == "say":
                        lines.append({"t": round(t, 2), "x": v})
                    elif kind == "shot":
                        lines.append({"t": round(t, 2), "img": v})
                    else:
                        lines.append({"t": round(t, 2), "gap": round(v, 2)})
                st["lines"] = lines
        return st

    def slide_at(self, pos):
        with self.lock:
            best = None
            for name, t in self.shots.items():
                if t <= pos + 0.5 and (best is None or t > best[1]):
                    best = (name, t)
            return best

    def now_text(self, url):
        """now_watching.txt while watching a recording."""
        with self.lock:
            pos, playing, alive = self.pos, self.playing, self.page_alive()
            out = [f"מצב: צפייה בהקלטה ({'אנגלית' if lecture_language() == 'en' else 'עברית'})",
                   f"הקלטה: {self.stem} (אורך {hms(self.duration)})"]
            if pos is None:
                out.append("אתה כאן: עוד לא התחלת לצפות" + ("" if alive else f". הנגן: {url}"))
            elif alive:
                out.append(f"אתה כאן: {hms(pos)} מתוך {hms(self.duration)} ({'מתנגן' if playing else 'בהשהיה'})")
            else:
                out.append(f"אתה כאן: {hms(pos)} מתוך {hms(self.duration)} - הנגן סגור, זה המקום האחרון. לפתוח שוב: {url}")
            out.append(f"עודכן: {datetime.datetime.now():%H:%M:%S}")
            work = "" if self.complete() else f" (עדיין בעבודה: {self.progress()}% מוכן)"
            out.append(f"תמלול מלא: {self.rel_transcript}{work}")
            if self.media_error:
                out.append("שים לב: הדפדפן לא מצליח לנגן את הקובץ, אז המיקום לא ידוע. כדאי לשאול את המשתמש באיזה זמן הוא.")
            if pos is not None:
                sl = self.slide_at(pos)
                if sl:
                    out.append(f"השקופית שעל המסך עכשיו: {self.rel_shots}/{sl[0]} (מ-{hms(sl[1])})")
                start = pos - NOW_BEFORE_S
                before, after = [], []
                for t, k, v in self.items():
                    if k == "gap":  # a part that is not transcribed yet, if it overlaps the minutes around you
                        if t <= pos + 0.5 and v >= start:
                            before.append((max(t, start), k, v))
                        elif pos + 0.5 < t <= pos + NOW_AFTER_S:
                            after.append((t, k, v))
                    elif start <= t <= pos + 0.5:
                        before.append((t, k, v))
                    elif pos + 0.5 < t <= pos + NOW_AFTER_S:
                        after.append((t, k, v))

                def fmt(t, k, v):
                    if k == "shot":
                        return f"[{hms(t)}] [צילום מסך: {self.rel_shots}/{v}]"
                    if k == "gap":
                        return f"[{hms(t)}] (החלק הזה עוד בתמלול - יהיה מוכן בקרוב)"
                    return f"[{hms(t)}] {v}"
                out += ["", f"מה נאמר ב-{NOW_BEFORE_S // 60} הדקות שלפני המקום שלך:"]
                out += [fmt(*x) for x in before] or ["(עוד אין כאן טקסט)"]
                if after:
                    out += ["", "ממש אחרי המקום שלך (עוד לא שמעת):"] + [fmt(*x) for x in after]
            return "\n".join(out)
