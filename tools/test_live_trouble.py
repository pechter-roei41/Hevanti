"""A live lecture when something goes wrong (System/Program/live_transcribe.py, run_live): a piece that fails, a transcript another
program holds, other speakers, sleep, no sound, muted speakers, a course change that fails, trouble in the last seconds. No model, no
sound card and no GPU: made-up speakers play made-up speech, a made-up Whisper answers, and the watchdog's clock is moved forward
instead of waiting. The normal lecture is in test_live_loop. Any OS, about half a minute:
  python3 tools/test_live_trouble.py"""
import builtins
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), BZM_NO_BROWSER="1")
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import numpy as np  # noqa: E402
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:900]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


SR, SPEED = 16000, 20.0   # (the made-up speakers play this many times faster than real time)
rng = np.random.default_rng(1)


def speech(sec):
    return (rng.normal(0, 0.15, int(sec * SR)).clip(-1, 1) * 32767).astype(np.int16)


def talk(pieces):
    """`pieces` sentences of 2.8 seconds with a pause after each: each is one piece for the transcript."""
    return np.concatenate([np.concatenate([speech(2.8), np.zeros(int(0.4 * SR), dtype=np.int16)]) for _ in range(pieces)])


class Clock:
    """The time module, with a monotonic clock that the test can move forward (the watchdog's clock)."""
    ahead = 0.0

    def __getattr__(self, name):
        return getattr(time, name)

    def monotonic(self):
        return time.monotonic() + Clock.ahead


class Speakers:
    """The sound of the computer, as Hevanti hears it: a clip for each time it is opened, from the device of that time."""
    clips, names, now = [], [], None

    def __init__(self, q):
        self.q, self.gen, self.sr, self.ch, self.name, self.opens, self.dead, self.stop = q, 0, SR, 1, "", 0, False, threading.Event()
        self.fed = [threading.Event() for _ in range(9)]
        Speakers.now = self

    def open(self):
        self.gen += 1
        self.opens += 1
        self.dead = False
        self.name = Speakers.names[min(self.opens, len(Speakers.names)) - 1]
        clip = Speakers.clips[self.opens - 1] if self.opens <= len(Speakers.clips) else speech(0)
        threading.Thread(target=self._feed, args=(self.gen, clip, self.fed[self.opens]), daemon=True).start()

    def _feed(self, gen, clip, fed):
        step = 2048
        for i in range(0, len(clip), step):
            if self.stop.is_set():
                return
            time.sleep(step / SR / SPEED)
            self.q.put((gen, time.time(), clip[i:i + step].tobytes()))
        fed.set()

    def alive(self):
        return not self.dead

    def close(self):
        self.stop.set()


class Default:
    """Which speakers Windows uses now, and whether they are muted."""
    ok, which, muted = False, "A", False

    def current(self):
        return Default.which

    def silenced(self):
        return Default.muted


class NoHotkey:
    def __init__(self, *a, **k):
        pass

    def start(self):
        pass

    stop = start


class Whisper:
    """The model: a numbered line for each piece. bad: the calls (from 1) that fail. on_call: called before each one."""

    def __init__(self, bad=(), on_call=None):
        self.n, self.bad, self.on_call, self.prompts, self.beams = 0, bad, on_call, [], []

    def transcribe(self, audio, **kw):
        self.n += 1
        n = self.n
        self.prompts.append(kw.get("initial_prompt") or "")
        self.beams.append(kw.get("beam_size"))
        if self.on_call:
            self.on_call(n)
        if n in self.bad:
            raise RuntimeError("out of memory")
        seg = type("Seg", (), {})()
        seg.text, seg.start = f"שורה {n}", 0.0
        return iter([seg]), None


L.time = Clock()
L._ensure_packages = lambda *a, **k: None
L.SCREEN_ENABLED, L.DRAFTS, L.MEDIA_STATUS, L.KEEP_LATE = False, False, "", False
L.AudioInput, L.DefaultSpeakers, L.PauseHotkey = Speakers, Default, NoHotkey
L.media_status_loop = lambda: None
L.start_quick_draft = lambda slot: None
L.MIN_CHUNK_S, L.MAX_CHUNK_S, L.GPU_MIN_CHUNK_S, L.GPU_MAX_CHUNK_S = 2, 4, 2, 4
L.IDLE_FLUSH_S = 10 ** 6
kicked, logged = [], []
L.kick_catchup = lambda: kicked.append(1)
L.log = lambda msg: logged.append(str(msg))
L.ERROR_LOG = os.path.join(TMP, "err.txt")
app = L.APP


def errors():
    return open(L.ERROR_LOG, encoding="utf-8").read() if os.path.exists(L.ERROR_LOG) else ""


def until(what, sec=10):
    end = time.time() + sec
    while time.time() < end and not what():
        time.sleep(0.02)
    return bool(what())


def lecture(course, clips, model, during=None, gpu=False, names=("רמקולים",), stop=None):
    """One lecture: the clips are played, during(session, live, speakers) is called once the first was heard, and it is stopped.
    Returns (session, live, the speakers, the transcript's lines)."""
    Speakers.clips, Speakers.names, Clock.ahead = clips, names, 0.0
    del logged[:], kicked[:]
    if os.path.exists(L.ERROR_LOG):
        os.remove(L.ERROR_LOG)
    L.get_model = lambda lang, stub_av=False: (model, 5 if gpu else 1, "test GPU" if gpu else "test CPU")
    L.create_course(course)
    s = app.start("live", "he", L.run_live, "he", course, course=course)
    until(lambda: s.ready and app.live is not None, 20)
    live, sp = app.live, Speakers.now
    sp.fed[1].wait(20)
    until(lambda: sp.q.qsize() == 0)
    if during:
        during(s, live, sp)
    app.command(dict(stop or {}, action="stop"))
    s.thread.join(30)
    lines = []
    if s.transcript and os.path.isfile(s.transcript):
        with open(s.transcript, encoding="utf-8") as f:
            lines = f.read().splitlines()
    return s, live, sp, lines


def words(lines):
    return [x.split("] ", 1)[1] for x in lines if x.startswith("[") and "] שורה" in x]


def notes(lines):
    return [x.split("] [", 1)[1].rstrip("]") for x in lines if "] [" in x]


def ended(lines):
    return bool(lines) and lines[-1].startswith("# סוף")


# ------------------------------------------------------------------------------- 1. one piece cannot be transcribed
seen = []
m = Whisper(bad=(2,), on_call=lambda n: seen.append(bool(app.live.info.get("stopping"))))
s, live, sp, tr = lecture("קטע שנכשל", [np.concatenate([talk(4), speech(2)])], m, during=lambda s, live, sp: setattr(s, "ready_at", s.ready_at - 600))
check("a piece fails: the lecture goes on, and all the other pieces are written", m.n >= 5 and words(tr) == [f"שורה {i}" for i in range(1, m.n + 1) if i != 2] and ended(tr), (m.n, tr))
check("...the transcript says where a piece is missing, once, in its place", notes(tr).count("קטע לא תומלל") == 1
      and [("לא תומלל" in x) for x in tr if x.startswith("[")].index(True) == 1, tr)
check("...the student is told, and the error is logged", any("לא הצלחתי לתמלל קטע" in x for x in logged) and "live chunk" in errors(), (logged, errors()[-200:]))
check("each piece is transcribed with the words before it (a word cut in two is understood)", m.prompts[0].strip() and "שורה" not in m.prompts[0] and "שורה 1" in m.prompts[1]
      and "שורה 3" in m.prompts[3], m.prompts)
check("the header says which course it is", " | קורס: קטע שנכשל" in tr[0], tr[:1])
check("while the last seconds are transcribed the pages say that it is stopping, and not before", seen[-1] is True and not any(seen[:4]), seen)
check("the saved card says how long the lecture was", s.saved and s.saved["minutes"] == 10 and s.saved["course"] == "קטע שנכשל", s.saved)
check("the live view is over once the lecture is saved", live.ended is True, live.ended)
s, live, sp, tr = lecture(L.NO_COURSE, [talk(1)], Whisper())
check("with no course the header names none", tr and "קורס" not in tr[0], tr[:1])

# ------------------------------------------------------------------------------- 2. another program holds the transcript for a moment
held = {"left": 0, "tries": 0}


def hold_open(path, mode="r", *a, **k):
    if "a" in mode and str(path).endswith(".txt") and held["left"] > 0:
        held["left"] -= 1
        held["tries"] += 1
        raise PermissionError(13, "held", path)
    return builtins.open(path, mode, *a, **k)


L.open = hold_open
s, live, sp, tr = lecture("קובץ תפוס", [talk(4)], Whisper(on_call=lambda n: held.update(left=3) if n == 2 else None))
check("the transcript is held for a second: the line is written after it, none is lost and none is written twice",
      held["tries"] == 3 and words(tr) == [f"שורה {i}" for i in range(1, len(words(tr)) + 1)] and len(words(tr)) >= 4 and not notes(tr) and ended(tr), (held, tr))

# ...or for longer: Word, a backup. Until 26.12.2026 about 3 seconds lost a line, and 5 seconds ended the whole lecture
LEFT_OUT, TOLD = "שורות שלא נכנסו לתמלול.txt", "קובץ התמלול תפוס"
hold = {"on": False, "until": 0.0, "half": False}


def is_transcript(path):
    return os.path.basename(str(path)) == os.path.basename(os.path.dirname(str(path))) + ".txt"


class HalfWritten:
    """A file on a full disk: a part of what is written gets in, and then it fails."""

    def __init__(self, f):
        self.f = f

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.f.close()

    def write(self, text):
        self.f.write(text[:9])
        self.f.flush()
        raise OSError(28, "No space left on device")


def hold_long(path, mode="r", *a, **k):
    if "a" in mode and is_transcript(path) and (hold["on"] or time.time() < hold["until"]):
        if hold["half"]:
            return HalfWritten(builtins.open(path, mode, *a, **k))
        raise PermissionError(13, "held", path)
    return builtins.open(path, mode, *a, **k)


def read(path):
    if not os.path.isfile(path):
        return []
    with builtins.open(path, encoding="utf-8") as f:
        return f.read().splitlines()


def in_order(lines, count):
    return words(lines) == [f"שורה {i}" for i in range(1, count + 1)]


L.open = hold_long
marked = []


def hold_and_mark(n):
    if n == 2:
        hold.update(until=time.time() + 5)
    if n == 3:
        app.session.mark_fn("חשוב")


m = Whisper(on_call=hold_and_mark)
s, live, sp, tr = lecture("תפוס חמש שניות", [talk(6)], m, during=lambda s, live, sp: marked.append(until(lambda: len(words(read(s.transcript))) >= 5, 9)))
check("the transcript is held for 5 seconds: the lecture goes on, and all that was said is written, in order, once it is free", marked == [True] and not s.error and m.n >= 6
      and in_order(tr, m.n) and ended(tr) and s.saved and "קטע לא תומלל" not in notes(tr), (marked, s.error, m.n, tr))
check("...a ★ pressed meanwhile is written too, once", sum("[סימון: חשוב]" in x for x in tr) == 1, tr)
check("...and for a few seconds the student is not told anything", not any(TOLD in x for x in logged), logged)
hold.update(until=0.0, on=False)

told = []


def held_long(s, live, sp):
    until(lambda: m.n >= 3)
    Clock.ahead += 15   # (under the 20 seconds that mean sleep)
    until(lambda: any(TOLD in x for x in logged), 3)
    told.append(sum(TOLD in x for x in logged))
    Clock.ahead += 15
    time.sleep(1.2)
    told.append(sum(TOLD in x for x in logged))


m = Whisper(on_call=lambda n: hold.update(on=True) if n == 2 else None)
s, live, sp, tr = lecture("תפוס עד הסוף", [talk(4)], m, during=held_long)
hold.update(on=False)
rest = read(os.path.join(os.path.dirname(s.transcript or "x"), LEFT_OUT))
check("held for longer: the student is told once, while the lecture goes on", told == [1, 1] and not s.error and m.n >= 4, (told, s.error, m.n, logged))
check("held until after the end: the lecture is saved, and what is missing is in a file beside the transcript", s.saved and words(tr) == ["שורה 1"]
      and words(rest) == [f"שורה {i}" for i in range(2, m.n + 1)] and ended(rest), (s.saved, tr, rest))
check("...the student is told its name, and the error is logged", any(LEFT_OUT in x for x in logged) and "held at the end" in errors() and "שורה" not in errors(), (logged[-6:], errors()[-300:]))

m = Whisper(on_call=lambda n: hold.update(on=True) if n == 2 else None)
s, live, sp, tr = lecture("משתחרר בסוף", [talk(3)], m, during=lambda s, live, sp: (until(lambda: m.n >= 3), threading.Timer(2.5, lambda: hold.update(on=False)).start()))
check("free again while the lecture is being saved: everything is in the transcript, and no other file is left", in_order(tr, m.n) and ended(tr) and s.saved
      and not os.path.exists(os.path.join(os.path.dirname(s.transcript), LEFT_OUT)), (m.n, tr))
hold.update(on=False)

m = Whisper(on_call=lambda n: hold.update(until=time.time() + 1.5, half=True) if n == 2 else None)
s, live, sp, tr = lecture("דיסק מלא", [talk(4)], m, during=lambda s, live, sp: until(lambda: len(words(read(s.transcript))) >= 4, 5))
hold.update(until=0.0, half=False)
check("a full disk for a moment: no half lines are left in the transcript", in_order(tr, m.n) and ended(tr) and all(x[:1] == "#" or (x[0] == "[" and x.count("[") == 1) for x in tr) and len(tr) == m.n + 2, tr)

m = Whisper(on_call=lambda n: app.session.mark_fn("\ud83d") if n == 1 else None)   # (half an emoji, as in a title that was cut)
s, live, sp, tr = lecture("תו שבור", [talk(4)], m)
check("a character that cannot be written: the lecture goes on, and nothing else is lost", not s.error and in_order(tr, m.n) and m.n >= 4 and ended(tr) and s.saved, (s.error, m.n, tr))

m = Whisper(on_call=lambda n: hold.update(on=True) if n == 2 else None)
s, live, sp, tr = lecture("נמחקת", [talk(3)], m, stop={"discard": True})
hold.update(on=False)
check("held, and the student chose to delete the lecture: nothing of it is left", not s.saved and not s.error
      and not [x for x in os.listdir(L.course_dir("נמחקת")) if os.path.isdir(os.path.join(L.course_dir("נמחקת"), x))], (s.saved, s.error, os.listdir(L.course_dir("נמחקת"))))
del L.open

# ------------------------------------------------------------------------------- 3. other speakers, sleep, no sound
Default.ok = True


def other_speakers(s, live, sp):
    Default.which = "B"
    until(lambda: sp.opens == 2)
    sp.fed[2].wait(10)
    until(lambda: sp.q.qsize() == 0)


m = Whisper()
s, live, sp, tr = lecture("אוזניות", [np.concatenate([talk(1), speech(1.5)]), talk(2)], m, during=other_speakers, names=("רמקולים", "אוזניות"))
note = next((i for i, x in enumerate(tr) if "[התקן שמע: אוזניות]" in x), 0)
check("other speakers are chosen in Windows: Hevanti follows them at once, and once", sp.opens == 2 and any("הוחלף: אוזניות" in x for x in logged), (sp.opens, logged))
check("...what was heard before is written first, then the note, and the lecture goes on", len(words(tr[:note])) == 2 and len(words(tr[note:])) >= 2 and ended(tr), tr)


def asleep(s, live, sp):
    Clock.ahead += 60
    until(lambda: sp.opens == 2)
    sp.fed[2].wait(10)
    until(lambda: sp.q.qsize() == 0)


s, live, sp, tr = lecture("שינה", [talk(1), talk(2)], Whisper(), during=asleep)
check("the computer slept: the sound is opened again, the transcript says so, and the lecture goes on", sp.opens == 2 and notes(tr) == ["התחברות מחדש: המחשב חזר ממצב שינה"]
      and len(words(tr)) >= 3 and ended(tr), (sp.opens, tr))


def no_sound(s, live, sp, steps=3):
    for k in range(steps):   # (each step is under the 20 seconds that mean sleep)
        Clock.ahead += 16
        until(lambda: sp.opens == k + 2, 1.2)
        time.sleep(0.6)


ended_procs = []
L.MEDIA_STATUS, L.MEDIA_PROC = "Playing", type("Proc", (), {"terminate": lambda self: ended_procs.append(1)})()   # (what media_status_loop keeps)
s, live, sp, tr = lecture("אין קול", [talk(1)], Whisper(), during=lambda *a: no_sound(*a, steps=5))
L.MEDIA_STATUS, L.MEDIA_PROC = "", None
check("the lecture ended: the small PowerShell that says what plays is closed", ended_procs == [1], ended_procs)
check("something plays and no sound arrives: the sound is opened again each time", sp.opens == 6, sp.opens)
check("...the student is told once to check the sound, and the transcript is not filled with notes", sum("לא מגיע סאונד למרות" in x for x in logged) == 1 and notes(tr) == [] and ended(tr),
      ([x for x in logged if "סאונד" in x], tr))
s, live, sp, tr = lecture("הפסקה", [talk(1)], Whisper(), during=no_sound)
check("nothing plays (a break): no word to the student, and the sound is opened again only after 45 seconds", sp.opens == 2 and not any("לא מגיע סאונד" in x for x in logged), (sp.opens, logged))

# ------------------------------------------------------------------------------- 4. muted speakers
warned = []


def mute(s, live, sp):
    Default.muted = True
    Clock.ahead += 3
    time.sleep(0.7)
    Clock.ahead += 3
    time.sleep(0.7)
    warned.append(live.info.get("sound_warn"))   # (muted for less than SILENCED_WARN_S)
    Clock.ahead += 9
    until(lambda: live.info.get("sound_warn"), 3)
    warned.append(live.info.get("sound_warn"))
    Default.muted = False
    Clock.ahead += 3
    until(lambda: not live.info.get("sound_warn"), 3)
    warned.append(live.info.get("sound_warn"))


s, live, sp, tr = lecture("השתקה", [talk(1)], Whisper(), during=mute)
Default.muted = Default.ok = False
check("the speakers are muted: the window says so after a few seconds, not at once, and stops when they play again",
      len(warned) == 3 and not warned[0] and "מושתקים" in (warned[1] or "") and not warned[2], warned)
check("...and the transcript has one note of it", notes(tr) == ["הרמקולים מושתקים"], tr)

# ------------------------------------------------------------------------------- 5. catching up on the graphics card fails
tried = []


def no_batch(*a):
    tried.append(1)
    raise RuntimeError("no batch here")


real_batch, L.transcribe_batch = L.transcribe_batch, no_batch
m = Whisper(on_call=lambda n: time.sleep(1.2) if n in (1, 10) else None)   # (two pieces take long: each time more than a piece waits behind)
s, live, sp, tr = lecture("השלמה שנכשלת", [talk(20)], m, gpu=True)
L.transcribe_batch = real_batch
check("catching up in one go does not work: it is tried once, and everything is transcribed piece by piece", tried == [1] and len(words(tr)) == m.n >= 20
      and not notes(tr).count("קטע לא תומלל") and ended(tr) and "batch" in errors(), (tried, m.n, tr))

# ------------------------------------------------------------------------------- 6. the lecture cannot move to the course that was chosen
real_move = L.move_folder


def held_folder(src, dst):
    raise PermissionError(13, "held", src)


def choose(course):
    return lambda s, live, sp: app.command({"action": "set_lecture_course", "course": course})


L.create_course("קורס שנבחר")
L.move_folder = held_folder
s, live, sp, tr = lecture("קורס ראשון", [talk(2)], Whisper(), during=choose("קורס שנבחר"))
L.move_folder = real_move
home = os.path.dirname(s.transcript or "")
check("a chosen course the lecture cannot move to: it stays whole where it was, and is saved there", os.path.dirname(home) == L.course_dir("קורס ראשון") and len(words(tr)) >= 2 and ended(tr)
      and s.saved and s.saved["course"] == "קורס ראשון" and s.saved["f"] == L.lib_rel(home) and not [x for x in os.listdir(L.course_dir("קורס שנבחר")) if os.path.isdir(os.path.join(L.course_dir("קורס שנבחר"), x))], (s.saved, tr))
check("...and the student is told where it is", any("נשארה ב\"קורס ראשון\"" in x for x in logged) and "move the lecture" in errors(), logged)

# ------------------------------------------------------------------------------- 7. trouble in the last seconds
m = Whisper(bad=(3,))
s, live, sp, tr = lecture("סוף שנכשל", [np.concatenate([talk(2), speech(2)])], m)
check("the last piece fails when stopping: the transcript says so, and the lecture is saved with its end", m.n == 3 and words(tr) == ["שורה 1", "שורה 2"]
      and notes(tr) == ["קטע לא תומלל"] and ended(tr) and s.saved, (m.n, tr))
real_fits = L.tail_piece_fits


def broken(*a):
    raise ValueError("broken")


L.tail_piece_fits = broken
s, live, sp, tr = lecture("סוף שנשבר", [np.concatenate([talk(2), speech(2)])], Whisper())
check("any other error in the last seconds: the lecture is still saved with its end, and the error is logged", len(words(tr)) == 2 and ended(tr) and s.saved and "last seconds" in errors(), (tr, errors()[-200:]))

# ------------------------------------------------------------------------------- 8. sound that is kept for after the lecture
L.KEEP_LATE, L.tail_piece_fits = True, lambda *a: False   # (no time for the last seconds: they are kept)
s, live, sp, tr = lecture("קול שנשמר", [np.concatenate([talk(2), speech(2)])], Whisper(), during=choose("קורס שנבחר"))
jobs = L.kept_jobs()
check("kept sound and a chosen course: the sound belongs to the transcript at its final place", os.path.dirname(os.path.dirname(s.transcript)) == L.course_dir("קורס שנבחר")
      and [j["transcript"] for _d, j, _w in jobs] == [s.transcript] and all(w for _d, _j, w in jobs), (s.transcript, jobs))
check("...and its transcription starts by itself, once the lecture is saved", kicked == [1], kicked)
L.tail_piece_fits = real_fits

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.stdout.flush()
os._exit(1 if fails else 0)   # (the made-up speakers' threads are not waited for)
