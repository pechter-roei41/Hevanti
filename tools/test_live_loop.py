"""The live lecture loop (System/Program/live_transcribe.py, run_live) with no model, no sound card and no GPU: a made-up
speaker plays made-up speech (noise and silence, 10x faster than real time) into Hevanti, and a made-up Whisper answers.
It checks what the student relies on during a lecture: what is cut where, what is written and what is not, the last
seconds when stopping, the audio device that disconnects, the transcript that falls behind, and the GPU's drafts and
catching up. Any OS, about 40 seconds:
  python3 tools/test_live_loop.py"""
import os
import re
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.update(BZM_DATA_DIR=tempfile.mkdtemp(), LOCALAPPDATA=tempfile.mkdtemp(), BZM_NO_BROWSER="1")
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import numpy as np  # noqa: E402
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


SR = 16000
SPEED = 10.0                     # the made-up speaker plays this many times faster than real time
rng = np.random.default_rng(1)


def speech(sec):
    return (rng.normal(0, 0.15, int(sec * SR)).clip(-1, 1) * 32767).astype(np.int16)


def silence(sec):
    return np.zeros(int(sec * SR), dtype=np.int16)


class FakeAudio:
    """The speakers, as Hevanti hears them: a clip, then the next one after a reconnect."""
    instances = []

    def __init__(self, q):
        self.q, self.gen, self.sr, self.ch, self.name, self.opened_at = q, 0, SR, 1, "test speakers", 0.0
        self.dead, self.opens, self.stop = False, 0, threading.Event()
        FakeAudio.instances.append(self)

    def open(self):
        self.gen += 1
        self.opens += 1
        self.dead = False
        clips = FakeAudio.clips
        if self.opens <= len(clips):
            threading.Thread(target=self._feed, args=(self.gen, clips[self.opens - 1]), daemon=True).start()

    def _feed(self, gen, clip):
        step = 2048
        for i in range(0, len(clip), step):
            if self.stop.is_set():
                return
            if FakeAudio.speed:
                time.sleep(step / SR / FakeAudio.speed)
            self.q.put((gen, time.time(), clip[i:i + step].tobytes()))
        FakeAudio.fed.set()

    def alive(self):
        return not self.dead

    def close(self):
        self.stop.set()


class NoSpeakers:
    ok = False

    def current(self):
        return None


class NoHotkey:
    made = []   # every one made, to see when it starts and that it is stopped

    def __init__(self, *a, **k):
        self.started = self.stopped = None
        NoHotkey.made.append(self)

    def start(self):
        self.started = time.time()

    def stop(self):
        self.stopped = time.time()


class FakeWhisper:
    """faster-whisper's WhisperModel as far as Hevanti uses it. delay: seconds per call. junk: calls that answer with
    a sound and no words (what the real model writes where there was no speech)."""

    def __init__(self, delay=0.0, junk=()):
        self.calls, self.delay, self.junk, self.n = [], delay, set(junk), 0

    def transcribe(self, audio, **kw):
        a = np.asarray(audio, dtype=np.float32)
        beam = kw.get("beam_size")
        time.sleep(self.delay)
        self.n += 1
        text = "♪ ♪" if (self.n - 1) in self.junk else f"שורה {self.n}"
        self.calls.append({"sec": len(a) / SR, "rms": float(np.sqrt(np.mean(a ** 2))), "tail": float(np.sqrt(np.mean(a[-int(0.1 * SR):] ** 2))),
                           "beam": beam, "text": text})

        class Seg:
            pass
        s = Seg()
        s.text, s.start = text, 0.0
        return iter([s]), None


L._ensure_packages = lambda *a, **k: None
L.SCREEN_ENABLED = False
L.MEDIA_STATUS = ""
L.AudioInput, L.DefaultSpeakers, L.PauseHotkey = FakeAudio, NoSpeakers, NoHotkey
L.media_status_loop = lambda: None
L.start_quick_draft = lambda slot: None   # (the Zipformer has its own test: no download and no pip here)
L.MIN_CHUNK_S, L.MAX_CHUNK_S, L.GPU_MIN_CHUNK_S, L.GPU_MAX_CHUNK_S = 2, 4, 3, 5
L.IDLE_FLUSH_S = 30.0
L.KEEP_LATE = False   # (the sound a slow computer cannot transcribe in time is kept since 17.12.2026: its own part at the end; the parts before it test skipping, what still happens with no room)
L.kick_catchup = lambda: None   # (the kept sound is transcribed by catchup_one, called by the test itself)
logged = []
real_log = L.log
L.log = lambda msg: (logged.append(str(msg)), real_log(msg))[0]
app = L.APP if getattr(L, "APP", None) is not None else L.App()
L.APP = app


def lines_of(path):
    with open(path, encoding="utf-8") as f:
        return [x.rstrip("\n") for x in f]


def run(name, clips, model, gpu=False, speed=SPEED, during=None, wait_s=40, discard=False):
    """One lecture: play the clips, call during(live, audio) while it runs, stop, and return what was written."""
    FakeAudio.clips, FakeAudio.speed, FakeAudio.fed, FakeAudio.instances = clips, speed, threading.Event(), []
    del logged[:]
    L.get_model = lambda lang, stub_av=False: (model, 5 if gpu else 1, "fake GPU" if gpu else "fake CPU")
    course = "בדיקה " + name
    L.create_course(course)
    s = app.start("live", "he", L.run_live, "he", course, course=course)
    end = time.time() + 20
    while time.time() < end and not (s.ready and app.live is not None):
        time.sleep(0.05)
    live, audio = app.live, FakeAudio.instances[0]
    FakeAudio.fed.wait(wait_s)
    if during:
        during(live, audio)
    time.sleep(0.5)
    app.command({"action": "stop", "discard": True} if discard else {"action": "stop"})
    s.thread.join(30)
    return live, audio, lines_of(s.transcript) if s.transcript and os.path.isfile(s.transcript) else []


def spoken(lines):
    """The lines of words (not the header, the notes in [...] or the end)."""
    return [x for x in lines if x.startswith("[") and "] " in x and not x.split("] ", 1)[1].startswith("[")]


# ---------------------------------------------------------------------------------------------- A: the normal lecture
clipA = np.concatenate([speech(3.0), silence(0.5), speech(3.0), silence(0.5), silence(5.0), speech(3.0), silence(0.5), speech(2.2)])
wA = FakeWhisper(junk={1})
live, audio, tr = run("רגיל", [clipA], wA)
words = spoken(tr)
check("a lecture: a header, the words with their times, and the end", tr and tr[0].startswith("# תמלול הרצאה") and tr[-1].startswith("# סוף") and words, tr[:3])
check("the words carry a time of day and the time since the start", all(re.match(r"\[\d\d:\d\d:\d\d \| \+\d+:\d\d:\d\d\] שורה \d+$", x) for x in words), words[:3])
check("no piece of silence is sent to the model (it would only invent words)", wA.calls and all(c["rms"] > L.SILENCE_RMS for c in wA.calls), [c["rms"] for c in wA.calls])
check("5 seconds of silence cost no call", sum(c["sec"] for c in wA.calls) < len(clipA) / SR - 3, (sum(c["sec"] for c in wA.calls), len(clipA) / SR))
check("a piece is cut in a pause, not in the middle of a word", all(c["tail"] < 0.002 for c in wA.calls[:2]), [round(c["tail"], 4) for c in wA.calls])
check("a piece with sounds and no words (♪) is not written", len(words) == len(wA.calls) - 1 and all("♪" not in x for x in tr), (len(words), len(wA.calls)))
check("the last seconds are transcribed when stopping", wA.calls[-1]["sec"] > 1.5 and words and words[-1].endswith("שורה %d" % wA.n), (wA.calls[-1], words[-1:]))
check("what was said is kept for the questions (live.all)", len(live.all) >= len(words), (len(live.all), len(words)))

# ------------------------------------------------------------------------ B: stopping before the first piece is full
wB = FakeWhisper()
live, audio, tr = run("קצר", [speech(2.5)], wB)
check("stopped before a piece was full: what was heard is still written", len(spoken(tr)) == 1 and tr[-1].startswith("# סוף"), tr)

# --------------------------------------------- B2: the speakers go idle (no sound at all): the end of what was said is written by itself
L.IDLE_FLUSH_S = 1.0
wB2, seen_mid = FakeWhisper(), []


def idle_wait(live, audio):
    time.sleep(3.0)   # (the sound is over; nothing arrives; the lecture is NOT stopped yet)
    seen_mid.append((len(live.all), wB2.n, live.lag))


live, audio, tr = run("שקט", [speech(2.5)], wB2, during=idle_wait)
check("the sound stops (an idle device sends nothing): the piece still filling is written after a few seconds, before anyone stops the lecture",
      seen_mid and seen_mid[0][0] == 1 and seen_mid[0][1] == 1, seen_mid)
check("...and it is written once (stopping later does not add it again)", len(spoken(tr)) == 1, tr)
L.IDLE_FLUSH_S = 30.0

# ------------------------------------------------------------------------------------- C: the device disconnects
wC = FakeWhisper()


def disconnect(live, audio):
    audio.dead = True    # the headphones are unplugged: the loop notices after a few seconds and opens the device again
    end = time.time() + 12
    while time.time() < end and audio.opens < 2:
        time.sleep(0.1)
    FakeAudio.fed.clear()
    FakeAudio.fed.wait(15)


live, audio, tr = run("התנתקות", [speech(3.0), speech(3.0)], wC, during=disconnect, wait_s=20)
check("the device disconnects: Hevanti opens it again by itself", audio.opens == 2 and audio.gen == 2, (audio.opens, audio.gen))
check("...and says so in the transcript (a note, not a word)", any("התחברות מחדש" in x for x in tr), tr[-4:])
check("...and the lecture goes on from the new device", len(spoken(tr)) >= 2 and "# סוף" in tr[-1], tr)
check("...and tells the student", any("התחברתי מחדש" in x or "התקן השמע" in x for x in logged), logged[-4:])

# ------------------------- C2: the first opening, a reconnection and the drafts fail: the lecture goes on, and each leaves one line in the error log
class FlakyAudio(FakeAudio):
    asked = 0

    def open(self):
        FlakyAudio.asked += 1
        if FlakyAudio.asked in (1, 3, 4):
            self.gen += 1
            raise OSError("no device: הרצאה סודית")
        super().open()


class NoDrafts(FakeWhisper):
    def transcribe(self, audio, **kw):
        if kw.get("beam_size") == 1:
            raise RuntimeError("no memory: הרצאה סודית")
        return super().transcribe(audio, **kw)


def unplugged(live, audio):
    audio.dead = True
    end = time.time() + 25
    while time.time() < end and audio.opens < 2:
        time.sleep(0.1)
    FakeAudio.fed.clear()
    FakeAudio.fed.wait(15)


err_log, L.ERROR_LOG = L.ERROR_LOG, os.path.join(tempfile.mkdtemp(), "err.txt")
L.AudioInput = FlakyAudio
live, audio, tr = run("תקלות קול", [np.concatenate([speech(4.0), silence(0.5)] * 3), speech(3.0)], NoDrafts(), gpu=True, during=unplugged, wait_s=20)
L.AudioInput = FakeAudio
said = open(L.ERROR_LOG, encoding="utf-8").read() if os.path.exists(L.ERROR_LOG) else ""
L.ERROR_LOG = err_log
check("the sound and the drafts fail for a while: the lecture still goes on to its end", audio.opens == 2 and len(spoken(tr)) >= 2 and "# סוף" in tr[-1], (audio.opens, tr))
check("...the first opening, the reconnection and the draft leave one line each", said.count("\n--- ") == 3 and said.count("OSError (") == 2 and said.count("RuntimeError (") == 1, said)
check("...with no text of the error (it can name the lecture)", said and "סודית" not in said, said)

# ----------------------------------------------------------------------------------------- D: the transcript falls behind
L.LAG_WARN_S = 1
L.LAG_WARN_HOLD_S = 0   # (a real lecture waits a minute of lag before it warns: test_core checks that)
wD = FakeWhisper(delay=1.2)
live, audio, tr = run("פיגור", [np.concatenate([speech(2.8), silence(0.4)] * 4)], wD, speed=20)
check("on the CPU, behind by more than the limit: a warning, and what to do", any("התמלול מאחר" in x and "המעבד" in x for x in logged), logged[-5:])
check("...and nothing is lost: the lecture is still transcribed to the end", len(spoken(tr)) >= 3 and tr[-1].startswith("# סוף"), tr)
L.LAG_WARN_S = 30

# ------------------------------------------------------------------------------- E: the GPU - drafts, and catching up
L.FAST_ON_LAG_S = 1
batches = []
L.transcribe_batch = lambda model, beam, audio16, prev: (batches.append(len(audio16) / SR), [(0.0, "קטע מהשלמת פיגור")])[1]
wE = FakeWhisper(delay=0.8)
drafts = []


def watch(live, audio):
    pass


FakeAudio.speed = 0
clipsE = [np.concatenate([speech(2.8), silence(0.4)] * 10)]     # 32 seconds, all in the queue at once: far behind
live, audio, tr = run("כרטיס מסך", clipsE, wE, gpu=True, speed=0)
check("on a GPU, far behind: everything that waited is transcribed in one go", batches and max(batches) > 5, batches)
check("...and its words are written", any("קטע מהשלמת פיגור" in x for x in tr), tr[-4:])
check("...and the transcript ends", tr and tr[-1].startswith("# סוף"))
L.FAST_ON_LAG_S = 10

# the draft of what is being said (GPU, nothing behind)
wF = FakeWhisper(delay=0.01)
seen = []


def poll(live, audio):
    pass


FakeAudio.clips, FakeAudio.speed, FakeAudio.fed, FakeAudio.instances = [speech(9.0)], 3, threading.Event(), []
del logged[:]
L.get_model = lambda lang, stub_av=False: (wF, 5, "fake GPU")
L.create_course("בדיקה טיוטה")
sF = app.start("live", "he", L.run_live, "he", "בדיקה טיוטה", course="בדיקה טיוטה")
end = time.time() + 20
while time.time() < end and not (sF.ready and app.live is not None):
    time.sleep(0.05)
liveF = app.live
end = time.time() + 15
while time.time() < end and not FakeAudio.fed.is_set():
    if liveF.draft:
        seen.append(liveF.draft)
    time.sleep(0.03)
app.command({"action": "stop"})
sF.thread.join(30)
check("on a GPU: a draft of what is being said while it is still being said", bool(seen), seen[:2])
check("...made with the fast setting, not the slow one", any(c["beam"] == 1 for c in wF.calls), [c["beam"] for c in wF.calls][:6])

# ---------------------------------------------------------------------------- G: the sound that waits has a ceiling
aq = L.AudioQueue(10, 4)
for i in range(10):
    aq.put((1, float(i), b"x"))
check("the queue of sound holds what fits", aq.qsize() == 10 and aq.dropped_total == 0 and aq.gap_seen == 0)
aq.put((1, 10.0, b"x"))
check("one more than the ceiling: the oldest are dropped, down to the newest few", aq.qsize() == 5 and aq.dropped_total == 6, (aq.qsize(), aq.dropped_total))
first = aq.get()
check("what is left is the newest, in order", first[1] == 6.0 and [aq.get()[1] for _ in range(4)] == [7.0, 8.0, 9.0, 10.0], first)
check("the reader is told how much was dropped before the buffer it took (once)", aq.gap_seen == 6, aq.gap_seen)
aq.gap_seen = 0
aq.put((1, 11.0, b"x"))
check("...and no gap is reported when nothing more was dropped", aq.get()[1] == 11.0 and aq.gap_seen == 0)

# a computer that cannot keep up: slow Whisper, sound that arrives much faster than it is transcribed
sizes = []
real_put = L.AudioQueue.put


def spy_put(self, item, block=True, timeout=None):
    real_put(self, item, block, timeout)
    sizes.append(self.qsize())


L.AudioQueue.put = spy_put
L.AUDIO_QUEUE_MAX, L.AUDIO_QUEUE_KEEP = 60, 20
wG = FakeWhisper(delay=0.3)
live, audio, tr = run("תקרה", [speech(45.0)], wG, speed=20, wait_s=30)
L.AudioQueue.put = real_put
L.AUDIO_QUEUE_MAX, L.AUDIO_QUEUE_KEEP = 7000, 1400
check("far behind: the sound that waits never goes over the ceiling", sizes and max(sizes) <= 60, max(sizes) if sizes else sizes)
skipped = [x for x in logged if "דילגתי על" in x]
check("...and the student is told what was skipped (how many seconds, and that it will not be transcribed)",
      bool(skipped) and re.search(r"דילגתי על \d+ שניות", skipped[0]) and "לא יתומלל" in skipped[0], skipped[:1])
notes = [x for x in tr if "[דילגתי על" in x]
check("...and the transcript says so where it happened", bool(notes) and tr.index(notes[0]) > 0, tr[:6])
words = spoken(tr)
check("...the lecture goes on after the gap, and ends properly", len(words) >= 3 and tr[-1].startswith("# סוף"), (len(words), tr[-2:]))
after = [x for x in tr[tr.index(notes[0]) + 1:] if x in words] if notes else []
check("...and words are written after the note (the lecture went on from \"now\")", len(after) >= 1, (len(words), len(after)))

# ------------------------------------------------------------------ H: the sound stops - "behind by N seconds" does not stay on the screen
lags = {"high": 0.0, "end": None}


def watch_lag(live, audio):
    end = time.time() + 20
    while time.time() < end:
        lags["high"] = max(lags["high"], live.lag)
        if lags["high"] > 0.5 and live.lag == 0.0:
            break
        time.sleep(0.1)
    lags["end"] = live.lag


wH = FakeWhisper(delay=1.5)
live, audio, tr = run("הפסקת קול", [speech(10.0)], wH, speed=20, during=watch_lag)
check("slow transcription: the transcript was behind while the sound played", lags["high"] > 0.5, lags)
check("...and when the sound stops and everything was transcribed, it says it is not behind (0), not the last value", lags["end"] == 0.0, lags)

# ------------------------------------------------------- I: a course chosen while it records - the lecture moves there when saved
chosen = {"r": None}


def choose_course(live, audio):
    chosen["r"] = app.command({"action": "set_lecture_course", "course": "קורס שנבחר בהקלטה"})


wI = FakeWhisper()
live, audio, tr = run("העברה", [speech(6.0)], wI, speed=20, during=choose_course)
dest_dir = os.path.dirname(os.path.dirname(app.session.transcript)) if app.session and app.session.transcript else ""
orig_dir = L.course_dir("בדיקה העברה")
check("a course chosen while it records: the command is accepted", chosen["r"] and chosen["r"]["ok"] and chosen["r"]["moves"], chosen)
check("...the lecture was saved in the chosen course, with its transcript and the end", os.path.normcase(dest_dir) == os.path.normcase(L.course_dir("קורס שנבחר בהקלטה")) and tr and tr[-1].startswith("# סוף"), (dest_dir, tr[-2:]))
check("...and nothing of it is left in the course it started in", not [d for d in os.listdir(orig_dir) if os.path.isdir(os.path.join(orig_dir, d))] if os.path.isdir(orig_dir) else True, os.listdir(orig_dir) if os.path.isdir(orig_dir) else "")
check("...and the student is told", any("הועברה לקורס" in x for x in logged), [x for x in logged if "קורס" in x][:3])
sv = app.session.saved if app.session else None
check("a lecture that was stopped says what was saved: the course it is in, minutes, slides and the lecture to open (and the count goes up)",
      sv and sv["course"] == "קורס שנבחר בהקלטה" and isinstance(sv["minutes"], int) and isinstance(sv["slides"], int) and sv["f"].startswith("קורס שנבחר בהקלטה/") and app.saved_n >= 1, (sv, app.saved_n))

# ------------------------------------------- J: stopped right after the start and the student chose to delete it: nothing is left
wJ = FakeWhisper()
live, audio, tr = run("מחיקה", [speech(3.0)], wJ, speed=20, discard=True)
cdir = L.course_dir("בדיקה מחיקה")
check("a lecture deleted right after it started: no lecture folder (transcript, slide pictures) is left in the course",
      not [d for d in os.listdir(cdir) if os.path.isdir(os.path.join(cdir, d))] if os.path.isdir(cdir) else True, os.listdir(cdir) if os.path.isdir(cdir) else "")
check("...it is not reported as saved (no 'saved' card)", app.session.saved is None, app.session.saved)
check("...and its transcript is gone", not app.session.transcript or not os.path.exists(app.session.transcript), app.session.transcript)

# ------------------------------- K: stopped with a long backlog on a slow computer: the save does not wait minutes (16.11.2026)
L.TAIL_BUDGET_S = 2
wK = FakeWhisper(delay=1.5)
t_stop = [0.0]


def stop_timed(live, audio):
    t_stop[0] = time.time()


live, audio, tr = run("זנב", [np.concatenate([speech(3.8), silence(0.2)] * 8)], wK, speed=400, wait_s=5, during=stop_timed)
took = time.time() - t_stop[0]
check("stopped with a backlog on a slow computer: the last seconds are skipped past the budget, and said",
      any("דילגתי על" in x and "אחרונות" in x for x in logged) and any("אחרונות: התמלול מאחר" in x for x in tr), (logged[-4:], tr[-3:]))
check("...so the lecture is saved within seconds (not after the whole backlog)", took < 15 and tr and tr[-1].startswith("# סוף"), (took, tr[-2:]))
L.TAIL_BUDGET_S = 20


# ------------------------------------------- J: on the CPU, with the quick draft, the pieces are the long ones (and never over the cap)
class FakeDraft:
    """The Zipformer as far as the loop uses it."""

    def __init__(self):
        self.fed_s, self.restarts = 0.0, 0

    def restart(self, a16=None):
        self.restarts += 1
        self.fed_s += 0 if a16 is None else len(a16) / SR

    def feed(self, a16):
        self.fed_s += len(a16) / SR

    def text(self):
        return "טיוטה"


drafts = []
L.CPU_MIN_CHUNK_S, L.CPU_MAX_CHUNK_S = 6, 10
L.start_quick_draft = lambda slot: (drafts.append(FakeDraft()), slot.__setitem__(0, drafts[-1]))
clipJ = np.concatenate([speech(7.5), silence(0.6)] * 6)
wJ = FakeWhisper()
live, audio, tr = run("קטעים ארוכים", [clipJ], wJ)
body = wJ.calls[:-1]
check("CPU, quick draft: the pieces are the long ones (6-10 s here), not the short ones (2-4 s)", body and all(5.9 <= c["sec"] <= 10.05 for c in body), [round(c["sec"], 1) for c in wJ.calls])
check("...and a piece is cut in a pause, not in the middle of a word", all(c["tail"] < 0.002 for c in body), [round(c["tail"], 4) for c in body])
check("...and the quick draft was fed all the sound, and started again after each piece", drafts and drafts[0].fed_s > 40 and drafts[0].restarts >= len(body), (drafts[0].fed_s, drafts[0].restarts, len(body)))
check("...and every word of the lecture is in the transcript (no hole between the pieces)", len(spoken(tr)) == len(wJ.calls) and abs(sum(c["sec"] for c in wJ.calls) - len(clipJ) / SR) < 5, (len(spoken(tr)), len(wJ.calls), sum(c["sec"] for c in wJ.calls)))

# stopped on a slow CPU with sound waiting: the quick draft of the last seconds is written (marked), not lost (6.12.2026)
L.TAIL_BUDGET_S = 2
wJ3 = FakeWhisper(delay=1.5)
logged.clear()
live, audio, tr = run("זנב מהטיוטה", [np.concatenate([speech(3.8), silence(0.2)] * 8)], wJ3, speed=400, wait_s=5, during=stop_timed)
check("CPU, stopped with a backlog: the last seconds are written from the quick draft, marked as a draft",
      any(x.rstrip().endswith(L.TAIL_DRAFT_MARK.strip()) and "טיוטה" in x for x in tr), tr[-4:])
check("...and the transcript says they came from the draft (not 'skipped')", any("נכתבו מהטיוטה המהירה" in x for x in tr) and not any("אחרונות: התמלול מאחר" in x for x in tr), tr[-4:])
check("...and the lecture is still saved with its end", tr and tr[-1].startswith("# סוף"), tr[-2:])
check("a draft line is marked; an empty draft writes nothing", L.tail_draft_line("  שיעורי  בית\nלשבוע הבא ") == "שיעורי בית לשבוע הבא" + L.TAIL_DRAFT_MARK and L.tail_draft_line(" ") == "", L.tail_draft_line("א ב"))
# the draft of a long skipped end: lines of a few seconds each (not one line of a minute), and its own budget, newest first (review of 6.12.2026)
cuts = L.tail_draft_cuts(65 * SR, SR)
check("the skipped end is cut in pieces of at most 12 s, in time order, covering all of it",
      cuts[0][0] == 0 and cuts[-1][1] == 65 * SR and all(b - a <= 12 * SR for a, b in cuts) and all(x[1] == y[0] for x, y in zip(cuts, cuts[1:])), cuts)
check("...cut where the given cut says (in a pause), and a short end is one piece",
      L.tail_draft_cuts(30 * SR, SR, lambda a: 9 * SR)[0] == (0, 9 * SR) and L.tail_draft_cuts(5 * SR, SR) == [(0, 5 * SR)])
L.TAIL_DRAFT_PIECE_S = (1, 2)
wJ4 = FakeWhisper(delay=1.5)
live, audio, tr = run("זנב בשורות", [np.concatenate([speech(3.8), silence(0.2)] * 8)], wJ4, speed=400, wait_s=5, during=stop_timed)
n_draft = sum(1 for x in tr if x.rstrip().endswith(L.TAIL_DRAFT_MARK.strip()))
check("a skipped end longer than a piece is written as several draft lines, each with its own time", n_draft >= 2, tr[-8:])
L.TAIL_DRAFT_BUDGET_S = 0
wJ5 = FakeWhisper(delay=1.5)
live, audio, tr = run("זנב בתקציב", [np.concatenate([speech(3.8), silence(0.2)] * 8)], wJ5, speed=400, wait_s=5, during=stop_timed)
n_draft = sum(1 for x in tr if x.rstrip().endswith(L.TAIL_DRAFT_MARK.strip()))
check("with no time left for the draft, only the newest piece is drafted, and the transcript says what is missing before it",
      n_draft == 1 and any("שניות לפניהן חסרות" in x for x in tr), tr[-6:])
L.TAIL_DRAFT_PIECE_S, L.TAIL_DRAFT_BUDGET_S = (8, 12), 8
L.TAIL_BUDGET_S = 20

L.CPU_MIN_CHUNK_S, L.CPU_MAX_CHUNK_S = 20, 100   # (a value over the cap: it is cut to what Whisper's window holds)
check("no piece is ever longer than Whisper's 30-second window", L.chunk_limits(False, "he", False, True, {})[1] == 30.0, L.chunk_limits(False, "he", False, True, {}))

# the quick draft is not there (failed, or no package): the short pieces, so a question is not left with 40 seconds missing
L.CPU_MIN_CHUNK_S, L.CPU_MAX_CHUNK_S = 6, 10
L.start_quick_draft = lambda slot: None
wJ2 = FakeWhisper()
live, audio, tr = run("בלי טיוטה", [clipJ], wJ2)
check("CPU, no quick draft: the short pieces (2-4 s here)", wJ2.calls and all(c["sec"] <= 4.05 for c in wJ2.calls[:-1]), [round(c["sec"], 1) for c in wJ2.calls])
L.CPU_MIN_CHUNK_S, L.CPU_MAX_CHUNK_S = 20, 28

# ------------------------------------------- K: a ★ pressed while the model still loads (7.12.2026: it was refused and lost)
wK, pressed = FakeWhisper(), []
FakeAudio.clips, FakeAudio.speed, FakeAudio.fed, FakeAudio.instances = [speech(2.5)], SPEED, threading.Event(), []


model_done = []


def slow_model(lang, stub_av=False):
    time.sleep(1.5)
    model_done.append(time.time())
    return wK, 1, "fake CPU"


L.get_model = slow_model
L.create_course("בדיקה סימון מוקדם")
sK = app.start("live", "he", L.run_live, "he", "בדיקה סימון מוקדם", course="בדיקה סימון מוקדם")
time.sleep(0.4)
rK = app.mark_moment("important")
pressed.append(L.datetime.datetime.now())
end = time.time() + 20
while time.time() < end and not (sK.ready and app.live is not None):
    time.sleep(0.05)
FakeAudio.fed.wait(20)
time.sleep(0.5)
app.command({"action": "stop"})
sK.thread.join(30)
trK = lines_of(sK.transcript) if sK.transcript and os.path.isfile(sK.transcript) else []
mk = [x for x in trK if x.endswith("[סימון: חשוב]")]
check("a ★ while the model loads: accepted and held", rK.get("ok") and rK.get("held"), rK)
check("...written once in the transcript when it starts, at the time it was pressed (not when the model was ready)",
      len(mk) == 1 and abs((L.datetime.datetime.strptime(mk[0][1:9], "%H:%M:%S") - pressed[0].replace(microsecond=0, year=1900, month=1, day=1)).total_seconds()) <= 1,
      (mk, pressed))
check("...before the first words", bool(mk) and bool(spoken(trK)) and trK.index(mk[0]) < trK.index(spoken(trK)[0]), trK[:4])
hk = NoHotkey.made[-1] if NoHotkey.made else None
check("the keys (Ctrl+Alt+M, Ctrl+Alt+P) are registered while the model loads, not only when the transcript starts",
      hk is not None and hk.started and model_done and hk.started < model_done[-1], (hk and hk.started, model_done))
check("...and given back when the lecture is stopped", hk is not None and hk.stopped, hk and hk.stopped)

# a lecture stopped while the model still loads: the keys are given back too (App._run), and nothing is written
del NoHotkey.made[:]
FakeAudio.clips, FakeAudio.speed, FakeAudio.fed, FakeAudio.instances = [speech(2.5)], SPEED, threading.Event(), []
L.get_model = slow_model
L.create_course("בדיקה ביטול בטעינה")
sC = app.start("live", "he", L.run_live, "he", "בדיקה ביטול בטעינה", course="בדיקה ביטול בטעינה")
time.sleep(0.4)
app.command({"action": "stop"})
sC.thread.join(30)
check("stopped while the model loads: the keys were registered and are given back",
      NoHotkey.made and NoHotkey.made[-1].started and NoHotkey.made[-1].stopped and sC.done, [(h.started, h.stopped) for h in NoHotkey.made])

# Hevanti closed right after a lecture started (the menu's "close Hevanti", the black window, the app's window): the lecture is not
# saved, as a stop within QUICK_STOP_S that the student chose to delete (10.12.2026: it was saved). An older lecture is saved as always.
L.close_our_windows = lambda wait=True: None   # (emergency_close would close the browser windows of Hevanti)
L.get_model = lambda lang, stub_av=False: (FakeWhisper(), 1, "fake CPU")


def quit_lecture(name, age, how):
    FakeAudio.clips, FakeAudio.speed, FakeAudio.fed, FakeAudio.instances = [speech(2.5)], SPEED, threading.Event(), []
    course = "בדיקה סגירה " + name
    L.create_course(course)
    s = app.start("live", "he", L.run_live, "he", course, course=course)
    end = time.time() + 20
    while time.time() < end and not (s.ready and s.ready_at and s.closing):
        time.sleep(0.05)
    s.ready_at -= age
    if how == "black":
        app.emergency_close()
    else:
        app.stop_session(wait=30, quitting=True)
    s.thread.join(30)
    left = [n for n in os.listdir(L.course_dir(course)) if os.path.isdir(os.path.join(L.course_dir(course), n))]
    return s, left


sQ, leftQ = quit_lecture("קצרה", 0, "quit")
check("Hevanti closed 2 seconds after the lecture started: no lecture folder, not reported as saved", leftQ == [] and sQ.discard and not sQ.saved, (leftQ, sQ.discard, sQ.saved))
sQ, leftQ = quit_lecture("ארוכה", L.QUICK_STOP_S + 5, "quit")
check("Hevanti closed after QUICK_STOP_S: the lecture is saved", len(leftQ) == 1 and not sQ.discard and sQ.saved, (leftQ, sQ.discard, sQ.saved))
sQ, leftQ = quit_lecture("חלון שחור", 0, "black")
check("the black window closed right after the lecture started: no lecture folder", leftQ == [] and sQ.discard, (leftQ, sQ.discard))
sQ, leftQ = quit_lecture("חלון שחור ארוכה", L.QUICK_STOP_S + 5, "black")
check("the black window closed after QUICK_STOP_S: the lecture is saved", len(leftQ) == 1 and not sQ.discard, (leftQ, sQ.discard))

# ---------------------------------------------------- M: a ★ pressed while the text before it is still being transcribed (laptop test 12.12.2026)
wM, pressed = FakeWhisper(delay=0.8), []


def press_star():
    end = time.time() + 30
    while time.time() < end and not (app.live is not None and len(app.live.all) >= 1):
        time.sleep(0.05)
    time.sleep(1.0)
    app.session.mark_fn("חשוב")
    pressed.append(time.time())


threading.Thread(target=press_star, daemon=True).start()
live, audio, tr = run("סדר סימון", [np.concatenate([speech(3.0), silence(0.5)] * 5)], wM, speed=1.0)
stamp = lambda x: x[1:9]
mi = [i for i, x in enumerate(tr) if x.endswith("[סימון: חשוב]")]
check("the ★ is written once", len(mi) == 1 and pressed, (mi, tr))
if mi:
    m = stamp(tr[mi[0]])
    check("the ★ comes after every line that began before it and before every line that began after it (time order in the file)",
          all(stamp(x) <= m for x in spoken(tr[:mi[0]])) and all(stamp(x) >= m for x in spoken(tr[mi[0] + 1:])), tr)
    check("the window's list has it in time order too", [t_ for t_, _ in live.all] == sorted(t_ for t_, _ in live.all), live.all)

# ----------------------- Z: the sound a slow computer cannot transcribe in time is kept, and transcribed after the lecture (17.12.2026)
L.KEEP_LATE = True
import wave  # noqa: E402
import shutil  # noqa: E402


def kept_now():
    return L.kept_jobs()


for d, _j, _w in kept_now():
    shutil.rmtree(d, ignore_errors=True)
L.AUDIO_QUEUE_MAX, L.AUDIO_QUEUE_KEEP = 60, 20
wZ = FakeWhisper(delay=0.3)
live, audio, tr = run("שמירה בצד", [speech(45.0)], wZ, speed=20, wait_s=30)
L.AUDIO_QUEUE_MAX, L.AUDIO_QUEUE_KEEP = 7000, 1400
jobs = kept_now()
check("far behind: the dropped sound is kept in a file (not skipped), for this lecture's transcript",
      len(jobs) == 1 and jobs[0][2] and os.path.normcase(jobs[0][1]["transcript"]) == os.path.normcase(app.session.transcript), jobs)
check("...outside the library (LOCALAPPDATA\\Hevanti\\kept-audio), never next to the lectures",
      jobs and os.path.normcase(jobs[0][0]).startswith(os.path.normcase(os.path.join(os.environ["LOCALAPPDATA"], "Hevanti", "kept-audio"))), jobs[:1])
kept_s = 0.0
for d, _j, wavs in jobs:
    for w in wavs:
        with wave.open(os.path.join(d, w), "rb") as f:
            kept_s += f.getnframes() / f.getframerate()
            check("...as mono 16 kHz", f.getnchannels() == 1 and f.getframerate() == L.TARGET_SR, (f.getnchannels(), f.getframerate()))
notes = [x for x in tr if L.KEEP_NOTE in x]
check("...the transcript says how much and from when, and that it comes after the lecture (no 'skipped')",
      notes and re.search(r"\[\d+ שניות מ-\d\d:\d\d:\d\d יתומללו אחרי סוף ההרצאה", notes[0]) and not any("[דילגתי על" in x for x in tr), tr[:6])
check("...and the black window says it was kept, not lost", any("נשמרו בצד ויתומללו אחרי סוף ההרצאה" in x for x in logged) and not any("לא יתומלל" in x for x in logged), logged[-6:])
check("...the lecture still goes on from 'now' and ends properly", len(spoken(tr)) >= 3 and tr[-1].startswith("# סוף"), tr[-3:])
heard = sum(c["sec"] for c in wZ.calls)
check("...and nothing is lost: what was transcribed live plus what was kept is the whole lecture",
      abs(heard + kept_s - 45.0) < 3.0, (round(heard, 1), round(kept_s, 1)))

# a lecture is running: the kept sound waits (it would make that lecture late)
busy = L.Session("live", "he")
app.session = busy
d, job, wavs = jobs[0]
check("while a lecture runs, the kept sound is not transcribed", L.catchup_one(d, job, wavs) == "paused" and os.listdir(d), os.listdir(d))
busy.done = True
wC = FakeWhisper()
before = lines_of(job["transcript"])
while True:
    jobs = kept_now()
    if not jobs:
        break
    r = L.catchup_one(*jobs[0], model=wC)
    if r != "done":
        break
after = lines_of(job["transcript"])
words_after = spoken(after)
check("after the lecture: the kept sound is transcribed, and its lines go into the transcript", r == "done" and len(words_after) > len(spoken(before)) and wC.calls, (r, len(spoken(before)), len(words_after)))
check("...in pieces of at most 28 s cut in pauses", wC.calls and all(c["sec"] <= 28.5 for c in wC.calls), [c["sec"] for c in wC.calls])
new = [x for x in after if x not in before]
check("...each note of a kept stretch is replaced once (two stretches may start in the same second)",
      sum("תומללו אחרי סוף ההרצאה" in x for x in after) == sum(L.KEEP_NOTE in x for x in before), [x for x in after if "אחרי סוף" in x])
check("...the new lines carry their own times, in time order among themselves (where they go between others: merge, below)",
      [L._elapsed(x) for x in new if "תומללו" not in x] == sorted(L._elapsed(x) for x in new if "תומללו" not in x)
      and all(L._elapsed(x) is not None for x in new if "תומללו" not in x), new)
check("...the note now says it was transcribed after the lecture", any("תומללו אחרי סוף ההרצאה" in x for x in after) and not any(L.KEEP_NOTE in x for x in after), [x for x in after if "אחרי סוף" in x])
check("...the header stays first and the end stays last", after[0].startswith("# תמלול") and after[-1].startswith("# סוף"), (after[0][:20], after[-1]))
check("...and the kept file is deleted", not kept_now() and not os.listdir(L.kept_dir()), os.listdir(L.kept_dir()))

# merge_kept by itself: quick-draft lines of the stretch go, others stay, a stretch that failed says it was skipped
st = 1_700_000_000.0
base = ["# תמלול הרצאה", f"[{L._clock(st + 10)} | +0:00:10] אחת", f"[{L._clock(st + 70)} | +0:01:10] [{L.keep_note(30, st + 20, last=True)}]",
        f"[{L._clock(st + 25)} | +0:00:25] טיוטה{L.TAIL_DRAFT_MARK}", f"[{L._clock(st + 90)} | +0:01:30] שלוש", "# סוף: 10:00"]
m = L.merge_kept(base, st, st + 20, 30, [(st + 20, "שתיים א"), (st + 35, "שתיים ב")])
check("merge: the new lines go between the lines around them, the draft of the stretch goes",
      [x.split("] ", 1)[1] for x in m[1:4]] == ["אחת", "שתיים א", "שתיים ב"] and not any(L.TAIL_DRAFT_MARK in x for x in m) and m[-1] == "# סוף: 10:00", m)
m2 = L.merge_kept(base, st, st + 20, 30, [], ok=False)
check("merge: a stretch that could not be transcribed is said to be skipped, and the draft stays", any("[דילגתי על 30 שניות מ-" in x for x in m2) and any(L.TAIL_DRAFT_MARK in x for x in m2), m2)

# stopping with a backlog: the last seconds are kept too (the save does not wait)
L.TAIL_BUDGET_S = 2
wK2 = FakeWhisper(delay=1.5)
t_stop = [0.0]
live, audio, tr = run("זנב שמור", [np.concatenate([speech(3.8), silence(0.2)] * 8)], wK2, speed=400, wait_s=5, during=stop_timed)
took = time.time() - t_stop[0]
L.TAIL_BUDGET_S = 20
check("stopped with a backlog: the last seconds are kept to transcribe after the lecture, and said",
      any(L.KEEP_NOTE in x and "אחרונות" in x for x in tr) and kept_now(), tr[-3:])
check("...and the lecture is still saved within seconds", took < 15 and tr[-1].startswith("# סוף"), took)
_src = _parts.source()
_kb = _src[_src.index("kept.save(resample(rest, buf_sr), rest_t)"):][:400]
check("...and only its newest piece is drafted: the rest is transcribed after the lecture anyway (the stop took 16.5 s on a no-GPU laptop)",
      "tail_draft(rest, buf_sr, TAIL_DRAFT_KEPT_BUDGET_S)" in _kb and L.TAIL_DRAFT_KEPT_BUDGET_S == 0, _kb[:200])

# the lecture is renamed or moved before its kept sound is transcribed: the sound follows it
jobs = kept_now()
lec = os.path.dirname(jobs[0][1]["transcript"]) if jobs else ""
r = app.change_lecture("rename_lecture", {"f": L.lib_rel(lec), "name": "שם חדש"}) if lec else {}
jobs = kept_now()
check("a lecture renamed before its kept sound was transcribed: the sound goes to the transcript at its new name",
      r.get("ok") and jobs and os.path.isfile(jobs[0][1]["transcript"]) and "שם חדש" in jobs[0][1]["transcript"], (r, jobs[:1]))
while kept_now():
    if L.catchup_one(*kept_now()[0], model=FakeWhisper()) != "done":
        break
after = lines_of(jobs[0][1]["transcript"]) if jobs else []
check("...and it is put in there (its note says so; the end stays last)",
      after and any("תומללו אחרי סוף ההרצאה" in x for x in after) and after[-1].startswith("# סוף"), after[-4:])
for d, _j, _w in kept_now():
    shutil.rmtree(d, ignore_errors=True)

# a transcript that cannot be written (held for good): tried 3 times, then that stretch is skipped (Hevanti must not stay open forever)
held = os.path.join(os.environ["BZM_DATA_DIR"], "held")
os.makedirs(os.path.join(held, "lecture.txt"), exist_ok=True)   # (a folder where the transcript should be: opening it always fails)
kz = L.KeptAudio(os.path.join(held, "lecture.txt"), "he", "", time.time() - 60)
L.os.path.isfile, real_isfile = (lambda p: True if p.endswith(os.path.join("held", "lecture.txt")) else real_isfile(p)), L.os.path.isfile
kz.save(np.zeros(L.TARGET_SR * 2, dtype=np.float32), time.time() - 30)
tries = {}
rs = [L.catchup_step(tries, model=FakeWhisper()) for _ in range(3)]
L.os.path.isfile = real_isfile
check("a transcript that cannot be written: tried 3 times, then the stretch is skipped (nothing waits forever)", rs == ["error"] * 3 and not kept_now(), (rs, kept_now()))

# the model fails on a kept stretch (no memory for a moment): the sound stays and is tried again. It was deleted after one failure, and those
# minutes of the lecture were lost (26.12.2026)
class FailingWhisper(FakeWhisper):
    """Fails on its first `times` calls."""

    def __init__(self, times):
        super().__init__()
        self.times = times

    def transcribe(self, audio, **kw):
        if self.times > 0:
            self.times -= 1
            raise RuntimeError("out of memory")
        return super().transcribe(audio, **kw)


def kept_stretch(name):
    """A saved lecture with one kept stretch of 5 seconds. -> its transcript."""
    course = "בדיקה כישלון"
    L.create_course(course)
    d = os.path.join(L.course_dir(course), name)
    os.makedirs(d)
    path, t0 = L.lecture_txt(d), time.time() - 60
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# תמלול הרצאה\n[{L._clock(t0 + 10)} | +0:00:10] [{L.keep_note(5, t0 + 10)}]\n# סוף: 10:00\n")
    k = L.KeptAudio(path, "he", course, t0)
    k.save(speech(5).astype(np.float32) / 32768.0, t0 + 10)
    return path


path = kept_stretch("כישלון חולף")
before, tries, mF = lines_of(path), {}, FailingWhisper(1)
r1 = L.catchup_step(tries, model=mF)
check("the model fails once on kept sound: the sound stays, and the transcript still says it will come", r1 == "error" and kept_now() and lines_of(path) == before, (r1, kept_now(), lines_of(path)))
r2 = L.catchup_step(tries, model=mF)
check("...the next try puts its words in the transcript", r2 == "done" and len(spoken(lines_of(path))) == 1 and not kept_now(), (r2, lines_of(path)))

path = kept_stretch("כישלון קבוע")
tries, mF = {}, FailingWhisper(99)
rs = [L.catchup_step(tries, model=mF) for _ in range(3)]
check("the model fails every time: 3 tries, then the transcript says it was skipped (Hevanti does not wait forever)",
      rs == ["error", "error", "failed"] and any("[דילגתי על 5 שניות" in x for x in lines_of(path)) and not kept_now(), (rs, lines_of(path)))

path = kept_stretch("קול תפוס")
real_wave_open, held_once = wave.open, [1]


def wave_held(f, mode=None):
    if mode == "rb" and held_once[0]:
        held_once[0] -= 1
        raise PermissionError(13, "held")
    return real_wave_open(f, mode)


tries, wave.open = {}, wave_held
try:
    rs = [L.catchup_step(tries, model=FakeWhisper())]
    rs.append(L.catchup_step(tries, model=FakeWhisper()) if kept_now() else "lost")
finally:
    wave.open = real_wave_open
check("the kept file cannot be read for a moment: tried again too", rs == ["error", "done"] and len(spoken(lines_of(path))) == 1, (rs, lines_of(path)))

# a lecture deleted right after it started keeps nothing
L.AUDIO_QUEUE_MAX, L.AUDIO_QUEUE_KEEP = 60, 20
live, audio, tr = run("שמירה ומחיקה", [speech(20.0)], FakeWhisper(delay=0.3), speed=20, wait_s=15, discard=True)
L.AUDIO_QUEUE_MAX, L.AUDIO_QUEUE_KEEP = 7000, 1400
check("a lecture deleted when it is stopped leaves no kept sound", not kept_now(), kept_now())

# no room on the disk: skipped as before
L.AUDIO_QUEUE_MAX, L.AUDIO_QUEUE_KEEP = 60, 20
del logged[:]
import _disk  # noqa: E402
with _disk.free_space(_disk.FULL):
    live, audio, tr = run("שמירה בלי מקום", [speech(45.0)], FakeWhisper(delay=0.3), speed=20, wait_s=30)
L.AUDIO_QUEUE_MAX, L.AUDIO_QUEUE_KEEP = 7000, 1400
check("no room on the disk: nothing is kept, the gap is skipped and said as before", not kept_now() and any("[דילגתי על" in x for x in tr), tr[:5])

# a YouTube lecture watched before, whose transcript another program holds at the moment it is opened again (an antivirus, OneDrive): it was
# read as an empty lecture, and stopping before anything played deleted the whole folder, slides too (26.12.2026)
Y_ID, Y_COURSE = "abcdefghijk", "יוטיוב"
L.create_course(Y_COURSE)
real_yt_read = L.read_yt_lecture


def yt_again(held="", times=99, discard=False, before=True):
    """Open the video, play nothing, stop. held: the file that cannot be opened while the old lecture is read, for its first `times` tries.
    -> (the names left in the course folder, what was read)."""
    import builtins
    import shutil
    cdir = L.course_dir(Y_COURSE)
    shutil.rmtree(cdir, ignore_errors=True)
    d = os.path.join(cdir, "סרטון")
    os.makedirs(os.path.join(d, L.SLIDES_NAME) if before else cdir)
    if before:
        with open(L.lecture_txt(d), "w", encoding="utf-8") as f:
            f.write(f"# תמלול סרטון יוטיוב (עברית) - https://www.youtube.com/watch?v={Y_ID} | מזהה: {Y_ID} | בדיקה\n[00:00:05] שורה ישנה\n")
        with open(os.path.join(d, L.SLIDES_NAME, "a.jpg"), "wb") as f:
            f.write(b"x")
        L.save_yt_state(d, L.Coverage([[0, 900]]), 900)
    got, left = [], [times]

    def held_open(path, mode="r", *a, **k):
        if held and "r" in mode and str(path).endswith(held) and left[0] > 0:
            left[0] -= 1
            raise PermissionError(13, "held")
        return builtins.open(path, mode, *a, **k)

    def read(ldir):
        L.open = held_open   # (only while the old lecture is read)
        try:
            got.append(real_yt_read(ldir))
        finally:
            del L.open
        return got[-1]

    L.read_yt_lecture = read
    FakeAudio.clips, FakeAudio.speed, FakeAudio.fed, FakeAudio.instances = [], 20, threading.Event(), []
    L.get_model = lambda lang, stub_av=False: (FakeWhisper(), 1, "fake CPU")
    try:
        s = app.start("live", "he", L.run_live, "he", Y_COURSE, course=Y_COURSE, yt={"id": Y_ID, "url": "https://www.youtube.com/watch?v=" + Y_ID, "start": 0})
        end = time.time() + 20
        while time.time() < end and not (s.ready and app.live is not None):
            time.sleep(0.05)
        app.command({"action": "stop", "discard": True} if discard else {"action": "stop"})
        s.thread.join(30)
    finally:
        L.read_yt_lecture = real_yt_read
    return sorted(f for _, _, fs in os.walk(cdir) for f in fs if not f.startswith(".")), got[0] if got else None


whole = ["a.jpg", "סרטון.txt"]
names, got = yt_again()
check("YouTube again, nothing played: the lecture from before stays", names == whole and got[0] == [(5, "שורה ישנה")], (names, got))
names, got = yt_again(held=".txt")
check("...also when its transcript could not be read", names == whole, names)
names, got = yt_again(held=".txt", discard=True)
check("...and when it is stopped at once and deleted", names == whole, names)
names, got = yt_again(held=".txt", times=2)
check("...a transcript held for a moment is read after all", got[0] == [(5, "שורה ישנה")], got)
names, got = yt_again(held=L.YT_STATE, times=2)
check("...and so is the place", got[3] == 900, got)
names, got = yt_again(before=False)
check("a new video that never played still leaves no empty lecture", names == [] and got is None, (names, got))

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.stdout.flush()
os._exit(1 if fails else 0)
