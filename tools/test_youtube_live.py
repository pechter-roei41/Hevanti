"""Transcribing a YouTube video while it plays (System/Program/live_transcribe.py, run_live with yt): the lines have the video's own time,
a part watched again is not written twice, jumps, a pause, double speed, a mark, the place that is kept, and going on another day. No
YouTube, no model, no sound card: a made-up player plays numbered sentences and reports its place as the page does, and a made-up
Whisper hears which sentences are in each piece. The time is the test's own, so nothing waits. Any OS, about half a minute:
  python3 tools/test_youtube_live.py"""
import json
import os
import re
import sys
import tempfile
import time
import urllib.request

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


SR, BLOCK = 16000, 1600   # (a block of sound is 0.1 s)
EVERY = 3.2               # sentence k of the video is said from second 3.2*k, for 2.8 seconds, and then a pause
SILENT = -1
OTHER = 60                # the "sentence" of another program that plays while the video is paused


class Clock:
    """The time module, with a time of day that only the player moves while a video is open (a slow computer changes nothing in it)."""
    at = None

    def __getattr__(self, name):
        return getattr(time, name)

    def time(self):
        return time.time() if Clock.at is None else Clock.at


def tone(k):
    return 300 + 50 * k


def sound(at, rate=1.0, k=None):
    """One block of the video's sound from second `at` (k: another program's sound)."""
    v = at + np.arange(BLOCK) / SR * rate
    n = np.floor(v / EVERY + 1e-9)
    on = (v - n * EVERY < 2.8) if k is None else np.ones(BLOCK, bool)
    hz = 300 + 50 * n if k is None else tone(k)
    on = on & (k != SILENT)
    return (np.where(on, 0.2 * np.sin(2 * np.pi * hz * np.arange(BLOCK) / SR), 0) * 32767).astype(np.int16)   # (50 Hz apart: whole waves in a block)


class Speakers:
    now = None

    def __init__(self, q):
        self.q, self.gen, self.sr, self.ch, self.name, self.dead = q, 0, SR, 1, "רמקולים", False
        Speakers.now = self

    def open(self):
        self.gen += 1
        self.dead = False

    def alive(self):
        return not self.dead

    def close(self):
        pass


class Default:
    ok = False

    def current(self):
        return None


class NoHotkey:
    def __init__(self, *a, **k):
        pass

    def start(self):
        pass

    stop = start


class Whisper:
    """Writes the numbers of the sentences it hears for at least a third of a second. pieces: how long each piece was."""

    def __init__(self):
        self.pieces, self.heard, self.batches = [], [], []

    def transcribe(self, audio, **kw):
        self.pieces.append(len(audio) / SR)
        got = []
        for i in range(0, len(audio) - 799, 800):
            part = np.asarray(audio[i:i + 800], dtype=np.float32)
            if float(np.sqrt(np.mean(part ** 2))) > 0.02:
                got.append(int(round((np.argmax(np.abs(np.fft.rfft(part, 16000))) - 300) / 50)))
        seg = type("Seg", (), {})()
        seg.text = " ".join(f"משפט{k}" for k in sorted(set(got)) if got.count(k) >= 6)
        seg.start = 0.0
        self.heard.append(seg.text)
        return iter([seg]), None


class Player:
    """YouTube's player in Hevanti's page: it plays, and says where it is every second and whenever something changes (ytReport)."""

    def __init__(self, live, sp):
        self.live, self.sp, self.pos, self.title, self.duration = live, sp, live.clock.last_pos, "מבוא לחשמל", 600.0

    def report(self, playing, rate=1.0, **more):
        self.live.clock.set(dict({"pos": self.pos, "playing": playing, "rate": rate, "title": self.title, "duration": self.duration, "visible": True}, **more))

    def _pass(self, sec, playing, rate=1.0, other=None, silent_page=False):
        start = L.time.time()
        for i in range(int(round(sec * SR / BLOCK))):
            Clock.at = start + i * BLOCK / SR
            if i % 10 == 0 and not silent_page:
                self.report(playing, rate)
            self.sp.q.put((self.sp.gen, start + i * BLOCK / SR, sound(self.pos, rate, other).tobytes()))
            if playing:
                self.pos += BLOCK / SR * rate
        Clock.at = start + sec
        if not silent_page:
            self.report(playing, rate)

    def play(self, first, last, rate=1.0, **k):
        """Play the sentences first..last (a jump there first, if it is not where the video is)."""
        self.pos = first * EVERY
        self._pass((last + 1 - first) * EVERY / rate, True, rate, **k)

    def pause(self, sec, other=None, **k):
        self._pass(sec, False, other=other, **k)
        self.heard()

    def rest(self, sec=10):
        """The video is paused for `sec` and no sound comes: what was heard until now is written, and the next piece starts with the next sound."""
        self.report(False)
        self.heard()
        L.IDLE_FLUSH_S = 0.3   # (only here: a thread that is late must not cut a sentence)
        until(lambda: self.live.pending_s == 0)
        L.IDLE_FLUSH_S = 10 ** 6
        Clock.at += sec
        self.report(False)

    def gap(self, sec, silence=False):
        """The video is paused for `sec`; silence: the speakers go on and send silence (some do), else no sound comes."""
        self.report(False)
        if silence:
            self._pass(sec, False, other=SILENT)
        else:
            Clock.at += sec
        self.report(False)

    def heard(self):
        """Until everything that was played reached the transcription."""
        until(lambda: self.sp.q.qsize() == 0)


L.time = Clock()
L._ensure_packages = lambda *a, **k: None
L.SCREEN_ENABLED, L.DRAFTS, L.MEDIA_STATUS = False, False, ""
L.AudioInput, L.DefaultSpeakers, L.PauseHotkey = Speakers, Default, NoHotkey
L.media_status_loop = lambda: None
L.start_quick_draft = lambda slot: None
L.MIN_CHUNK_S, L.MAX_CHUNK_S = 2, 4
L.IDLE_FLUSH_S = 10 ** 6    # (seconds of the real clock with no sound at all, before what was heard is written: see Player.rest)
L.TAIL_BUDGET_S = 10 ** 6   # (the player's time runs fast: the end is not cut short)
logged = []
L.log = lambda msg: logged.append(str(msg))
L.ERROR_LOG = os.path.join(TMP, "err.txt")
app, VID = L.APP, "abcdefghijk"
URL = "https://www.youtube.com/watch?v=" + VID


def until(what, sec=20):
    end = time.time() + sec
    while time.time() < end and not what():
        time.sleep(0.01)
    return bool(what())


def in_one_go(model, beam, audio, prev):
    """transcribe_batch: a long stretch on a GPU, a line for each sentence with the second at which it starts."""
    first, count = {}, {}
    for i in range(0, len(audio) - 799, 800):
        part = np.asarray(audio[i:i + 800], dtype=np.float32)
        if float(np.sqrt(np.mean(part ** 2))) > 0.02:
            k = int(round((np.argmax(np.abs(np.fft.rfft(part, 16000))) - 300) / 50))
            first.setdefault(k, i / SR)
            count[k] = count.get(k, 0) + 1
    model.batches.append(len(audio) / SR)
    return [(at, f"משפט{k}") for k, at in first.items() if count[k] >= 6]


L.transcribe_batch = in_one_go


def watch(course, during, lang="he", start=0, stop=None, early=None, gpu=False):
    """Open the video in a course, during(player, live, session), stop. Returns (session, live, model, the transcript's lines)."""
    model = Whisper()

    def get_model(lang, stub_av=False):
        if early:
            early()
        return (model, 5, "test GPU") if gpu else (model, 1, "test CPU")
    L.get_model = get_model
    L.create_course(course)
    s = app.start("live", lang, L.run_live, lang, course, course=course, yt={"id": VID, "url": URL, "start": start})
    until(lambda: s.ready and app.live is not None)
    live = app.live
    p = Player(live, Speakers.now)
    Clock.at = time.time()
    during(p, live, s)
    if live.clock.now()[1]:
        p.report(False)   # (the student pauses, and then stops)
    p.heard()
    app.command(dict(stop or {}, action="stop"))
    s.thread.join(30)
    Clock.at = None
    return s, live, model, read(s.transcript)


def read(path):
    if not path or not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        return f.read().splitlines()


def said(lines):
    """[(the second written, [the sentences])] of the lines of words."""
    out = []
    for x in lines:
        m = re.match(r"\[(\d+):(\d\d):(\d\d)\] (משפט.*)$", x)
        if m:
            out.append((int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)), [int(k) for k in re.findall(r"\d+", m.group(4))]))
    return out


def sentences(lines):
    return [k for _, ks in said(lines) for k in ks]


def in_place(lines):
    """Every line has the time at which its first sentence is said in the video (whole seconds, and a piece may begin in the pause before it),
    and goes on from there."""
    return bool(said(lines)) and all(ks == list(range(ks[0], ks[-1] + 1)) and 0 <= ks[0] * EVERY - t <= 1.4 for t, ks in said(lines))


def folders(course):
    d = L.course_dir(course)
    return sorted(n for n in os.listdir(d) if os.path.isdir(os.path.join(d, n))) if os.path.isdir(d) else []


def state(s):
    with open(os.path.join(os.path.dirname(s.transcript), L.YT_STATE), encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------------------- 1. a video watched from its beginning, and going on another day
s, live, model, tr = watch("רצוף", lambda p, live, s: p.play(0, 9))
check("a video: every sentence is written once, in order, at the time it is said in the video", sentences(tr) == list(range(10)) and in_place(tr), tr)
check("the header says that it is a video, and which", len(tr) > 2 and L.YT_HEAD.match(tr[0]) and URL in tr[0] and f"מזהה: {VID}" in tr[0] and "(עברית)" in tr[0] and tr[0].endswith("| קורס: רצוף"), tr[:1])
check("...then the video's name, once, and one end", tr[1] == L.YT_TITLE + "מבוא לחשמל" and sum(x.startswith(L.YT_TITLE) for x in tr) == 1
      and tr[-1].startswith("# סוף: ") and sum(x.startswith("# סוף") for x in tr) == 1, tr)
check("the lecture is named after the video", s.title == "מבוא לחשמל", s.title)
check("the place and the parts that were transcribed are kept", abs(state(s)["pos"] - 32) < 0.1 and len(state(s)["covered"]) == 1 and state(s)["covered"][0][0] < 1 and 30 < state(s)["covered"][0][1] < 33, state(s))

between = []


def with_a_break(p, live, s):
    p.play(0, 4)
    p.rest(90)
    until(lambda: len([1 for _, x in live.all if "משפט" in x]) == 5)
    between.append(sentences([f"[00:00:00] {x}" for _, x in live.all]))
    p.play(5, 9)


s0, live0, model0, tr0 = watch("הפסקה", with_a_break)
check("paused for a minute and a half, with no sound: what was said is written at once, not when the video goes on", between == [[0, 1, 2, 3, 4]], between)
check("...and it goes on with the right times", sentences(tr0) == list(range(10)) and in_place(tr0), tr0)

place = []
s2, live2, model2, tr2 = watch("רצוף", lambda p, live, s: (place.append((p.pos, s.title, len(live.all))), p.play(10, 14), p.heard(), place.append(read(s.transcript))))
check("opened again: it goes on in the same lecture, from the place it was left, with the text from before", folders("רצוף") == [os.path.basename(os.path.dirname(s.transcript))]
      and abs(place[0][0] - 32) < 0.1 and place[0][1] == "מבוא לחשמל" and place[0][2] == len(said(tr)), (folders("רצוף"), place))
check("...the new part comes after the old one, with one header, one name and one end", sentences(tr2) == list(range(15)) and in_place(tr2)
      and [sum(x.startswith(h) for x in tr2) for h in ("# תמלול", L.YT_TITLE, "# סוף")] == [1, 1, 1] and sum(x.startswith("# תמלול") for x in place[1]) == 1, (tr2, place[1]))
s3, live3, model3, tr3 = watch("רצוף", lambda p, live, s: p.play(3, 8))
check("...and a part that was transcribed on another day is not written again", said(tr3) == said(tr2) and abs(state(s3)["pos"] - 9 * EVERY) < 0.1 and not model3.pieces, (tr3, model3.pieces))
s4, live4, model4, tr4 = watch("רצוף", lambda p, live, s: place.append(p.pos), start=70)
check("a link that names a moment opens there, not at the place that was kept", place[-1] == 70, place)

# ------------------------------------------------------------------------------- 2. jumps
s, live, model, tr = watch("קפיצות", lambda p, live, s: (p.play(0, 5), p.rest(), p.play(1, 4), p.rest(), p.play(6, 7)))
check("back to a part that was heard: it is not written twice, and the video goes on as before", sentences(tr) == list(range(8)) and in_place(tr), tr)
s, live, model, tr = watch("דילוג", lambda p, live, s: (p.play(0, 2), p.rest(), p.play(20, 23), p.rest(), p.play(3, 5)))
check("a jump ahead, then back to what was skipped: all is written at its own time, in the video's order", sentences(tr) == [0, 1, 2, 3, 4, 5, 20, 21, 22, 23] and in_place(tr), tr)
check("...and what was skipped and never played is not counted as transcribed", len(state(s)["covered"]) == 2, state(s))

# ------------------------------------------------------------------------------- 3. sound that is not the video's
s, live, model, tr = watch("השהיה", lambda p, live, s: (p.play(0, 2), p.rest(), p.pause(9.6, other=OTHER), p.rest(), p.play(3, 5)))
check("the video is paused and something else plays: that is not written, and the video goes on", sentences(tr) == list(range(6)) and in_place(tr), tr)
s, live, model, tr = watch("הדף נסגר", lambda p, live, s: (p.play(0, 2), p.report(False, closed=True), p.pause(9.6, other=OTHER, silent_page=True)))
check("the video's page was closed: what is heard after it is not written", sentences(tr) == [0, 1, 2], tr)
s, live, model, tr = watch("הדף נעלם", lambda p, live, s: (p.play(0, 2), p.play(OTHER, OTHER + 9, silent_page=True)))
check("the page stopped reporting without a word (the browser crashed): the sound is not written once 12 seconds passed", sentences(tr)[:3] == [0, 1, 2] and 3 <= len(sentences(tr)) <= 8, tr)

# ------------------------------------------------------------------------------- 4. speed
s, live, model, tr = watch("מהירות", lambda p, live, s: (p.play(0, 11, rate=2.0), p.rest(), p.play(12, 14)))
check("double speed: every sentence is written once, at the video's time and not the clock's", sentences(tr) == list(range(15)) and in_place(tr), tr)
check("...and all of it is counted as transcribed", len(state(s)["covered"]) == 1 and state(s)["covered"][0][1] > 45, state(s))

# ------------------------------------------------------------------------------- 5. a mark
marked = []


def star(p, live, s):
    p.play(0, 3)
    marked.append(app.command({"action": "mark", "kind": "חשוב"}))
    marked.append([x for _, x in live.all if "סימון" in x])
    p.play(4, 5)


s, live, model, tr = watch("סימון", star)
rows = [x for x in tr if x.startswith("[")]
stars = [i for i, x in enumerate(rows) if "[סימון: חשוב]" in x]
check("a mark: one line, at the place in the video where it was pressed, among the sentences", marked[0].get("ok") and stars and len(stars) == 1 and rows[stars[0]].startswith("[00:00:12] ") and 0 < stars[0] < len(rows) - 1, (marked, tr))
check("...it shows at once in the live lines", marked[1] == ["[סימון: חשוב]"], marked)
s, live, model, tr = watch("סימון מוקדם", lambda p, live, s: p.play(2, 3), start=6, early=lambda: marked.append(app.command({"action": "mark", "kind": "חשוב"})))
check("a mark pressed while the model loads is written once, where the video opens", marked[-1].get("held") and [x for x in tr if "[סימון" in x] == ["[00:00:06] [סימון: חשוב]"], (marked[-1], tr))

# ------------------------------------------------------------------------------- 6. the place that is kept
kept = []


def long_watch(p, live, s):
    p.play(0, 13)
    p.heard()
    until(lambda: os.path.isfile(os.path.join(os.path.dirname(s.transcript), L.YT_STATE)), 5)
    kept.append(state(s) if os.path.isfile(os.path.join(os.path.dirname(s.transcript), L.YT_STATE)) else {"pos": 0, "covered": []})


s, live, model, tr = watch("נשמר בדרך", long_watch)
check("the place is kept while it plays, so a computer that shuts down does not lose it", kept[0]["pos"] > 25 and kept[0]["covered"], kept)


def to_the_end(p, live, s):
    p.duration = 4 * EVERY
    p.play(0, 3)


s, live, model, tr = watch("עד הסוף", to_the_end)
check("a video watched to its end opens at its beginning the next time", state(s)["pos"] == 0 and sentences(tr) == [0, 1, 2, 3], (state(s), tr))

# ------------------------------------------------------------------------------- 7. what is not kept, and other things that happen
s, live, model, tr = watch("לא נוגן", lambda p, live, s: p.pause(5, other=OTHER))
check("a video that never played leaves no lecture", folders("לא נוגן") == [], folders("לא נוגן"))
s, live, model, tr = watch("נמחק", lambda p, live, s: p.play(0, 3), stop={"discard": True})
check("a new video that is stopped and deleted leaves no lecture", folders("נמחק") == [], folders("נמחק"))
s, live, model, tr = watch("רצוף", lambda p, live, s: p.play(15, 16), stop={"discard": True})
check("...one that was watched before keeps its lecture", sentences(tr)[:15] == list(range(15)) and tr[-1].startswith("# סוף"), tr)


raw = []   # the transcript as it is while the video plays (what a computer that shuts down leaves), before it is put in order at the end


def other_device(p, live, s):
    p.play(0, 2)
    p.heard()
    p.sp.name, p.sp.dead = "אוזניות", True
    until(lambda: p.sp.gen > 1)
    p.play(3, 5)
    p.heard()
    raw.append(read(s.transcript))


s, live, model, tr = watch("אוזניות", other_device)
check("other headphones: the video goes on, and its transcript has no line of the computer's clock", Speakers.now.gen == 2 and any("אוזניות" in x for x in logged) and sentences(tr) == list(range(6))
      and not any("התקן" in x or " | +" in x for x in tr + raw[0]), (Speakers.now.gen, tr, raw))
s, live, model, tr = watch("אנגלית", lambda p, live, s: p.play(0, 1), lang="en")
check("a video in English says so in its header, and is recognised when it is opened again", tr and "(אנגלית)" in tr[0] and L.find_yt_lecture("אנגלית", VID) == os.path.dirname(s.transcript), tr[:1])
names = []


def renamed(p, live, s):
    p.play(0, 1)
    p.title = "שיעור 2"
    p.play(2, 3)
    names.append(s.title)


s, live, model, tr = watch("שם חדש", renamed)
check("the video's name changed while it plays: the lecture is called by the new one", names == ["שיעור 2"], names)

# ------------------------------------------------------------------------------- 8. things that happen in the middle of a piece, with pieces as long as the real ones
# (27.12.2026: a piece got one place in the video, of the moment it began. What came after a jump inside it was lost or written at a wrong time)
L.MIN_CHUNK_S, L.MAX_CHUNK_S = 10, 18


def right(tr, *parts):
    """Every sentence of these parts is written, none twice, each line at its own time."""
    return sorted(sentences(tr)) == sorted(k for a, b in parts for k in range(a, b + 1)) and in_place(tr)


for what, do, parts in (
        ("a jump ahead", lambda p: (p.play(0, 6), p.play(25, 34)), [(0, 6), (25, 34)]),
        ("...and then back to what was skipped", lambda p: (p.play(0, 6), p.play(25, 34), p.play(7, 16)), [(0, 16), (25, 34)]),
        ("back to a part that was heard, and a jump on from it", lambda p: (p.play(0, 11), p.play(3, 6), p.play(12, 22)), [(0, 22)]),
        ("back to a part that was heard, and on from it without a jump", lambda p: (p.play(0, 11), p.play(8, 22)), [(0, 22)]),
        ("back by a few sentences, again and again", lambda p: (p.play(0, 7), p.play(5, 9), p.play(7, 12), p.play(11, 20)), [(0, 20)]),
        ("double speed and back", lambda p: (p.play(0, 10, rate=2.0), p.play(11, 14), p.play(15, 28, rate=1.5)), [(0, 28)]),
        ("a pause of 8 seconds, the speakers send silence", lambda p: (p.play(0, 6), p.gap(8, silence=True), p.play(7, 16)), [(0, 16)]),
        ("a pause of a minute, the speakers send silence", lambda p: (p.play(0, 6), p.gap(60, silence=True), p.play(7, 16)), [(0, 16)]),
        ("four pauses of 3 seconds, no sound comes", lambda p: (p.play(0, 6), p.gap(3), p.play(7, 8), p.gap(3), p.play(9, 10), p.gap(3), p.play(11, 12), p.gap(3), p.play(13, 24)), [(0, 24)]),
        ("another program plays in a pause", lambda p: (p.play(0, 6), p.pause(8, other=OTHER), p.play(7, 16)), [(0, 16)]),
        ("a short sound of another program in a long pause", lambda p: (p.play(0, 6), p.rest(30), p.pause(0.3, other=OTHER), p.gap(60), p.play(7, 26)), [(0, 26)])):
    s, live, model, tr = watch(f"קטעים {parts} {len(what)}", lambda p, live, s: do(p))
    check(f"in the middle of a piece: {what}: nothing is lost, nothing twice, and all at its own time", right(tr, *parts), tr[2:])


def blink(p, live, s):
    p.play(0, 1)
    p.report(False)   # (the player stops to load for a moment)
    Clock.at += 0.3
    p.play(2, 12)


s, live, model, tr = watch("טעינה קצרה", blink)
check("the player stops to load for a moment: the sentences around it stay in one piece", right(tr, (0, 12)) and len(said(tr)) <= 4 and said(tr)[0][1] == [0, 1, 2, 3], tr[2:])
s, live, model, tr = watch("שוב", lambda p, live, s: (p.play(0, 11), p.play(0, 11)))
check("a part that is watched again is not even sent to be transcribed", right(tr, (0, 11)) and sum(model.pieces) < 12 * EVERY + 2, model.pieces)
s, live, model, tr = watch("מושהה", lambda p, live, s: (p.play(0, 6), p.pause(40, other=OTHER)))
check("...nor what another program plays while the video is paused", right(tr, (0, 6)) and not any(f"משפט{OTHER}" in x for x in model.heard), model.heard)


# the same in a live lecture: there the words were kept, and their times were early by the length of every break until then
class NoVideo:
    last_pos = 0.0

    def set(self, d):
        pass


def lecture(course, during, gpu=False):
    """A live lecture with the same speakers. during(player, talk): talk(a, b) says these sentences. -> [(second written, second said, [sentences])]."""
    model = Whisper()
    L.get_model = lambda lang, stub_av=False: (model, 5 if gpu else 1, "test GPU" if gpu else "test CPU")
    L.CPU_MIN_CHUNK_S, L.CPU_MAX_CHUNK_S = 10, 18
    L.create_course(course)
    s = app.start("live", "he", L.run_live, "he", course, course=course)
    until(lambda: s.ready and app.live is not None)
    app.live.clock = NoVideo()
    p, begun, at = Player(app.live, Speakers.now), time.time(), {}
    Clock.at = begun

    def talk(a, b):
        at.update({k: Clock.at - begun + (k - a) * EVERY for k in range(a, b + 1)})
        p.play(a, b)
    during(p, talk)
    p.heard()
    del app.live.clock
    app.command({"action": "stop"})
    s.thread.join(30)
    Clock.at = None
    out = []
    for x in read(s.transcript):
        m = re.match(r"\[\S+ \| \+(\d+):(\d\d):(\d\d)\] (משפט.*)$", x)
        if m:
            ks = [int(k) for k in re.findall(r"\d+", m.group(4))]
            out.append((int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)), at.get(ks[0]), ks))
    lecture.model = model
    return out


for what, do, last in (
        ("three breaks of 3 seconds with no sound", lambda p, talk: (talk(0, 6), p.gap(3), talk(7, 9), p.gap(3), talk(10, 12), p.gap(3), talk(13, 24)), 24),
        ("a break of a minute and a half with a short sound in it", lambda p, talk: (talk(0, 6), p.rest(30), p.pause(0.3, other=OTHER), p.gap(60), talk(7, 18)), 18)):
    got = lecture("חיה " + str(last), do)
    check(f"a live lecture, {what}: every line has the time at which it was said", [k for _, _, ks in got for k in ks if k != OTHER] == list(range(last + 1))
          and all(-1.4 <= t - was <= 1.4 for t, was, _ in got), got)

# a GPU that fell behind takes everything that waits in one go: the breaks are inside it
L.GPU_MIN_CHUNK_S, L.GPU_MAX_CHUNK_S = 10, 18


def behind(*steps):
    """All of this waits before the first piece is transcribed."""
    def go(p, *a):
        until(lambda: p.sp.q.qsize() == 0)
        real, p.sp.q.put = p.sp.q.put, lambda x: waiting.append(x)
        waiting = []
        for step in steps:
            step(p, *a)
        with p.sp.q.mutex:
            p.sp.q.queue.extend(waiting)
            p.sp.q.not_empty.notify()
        p.sp.q.put = real
    return go


jumps = behind(lambda p, live, s: p.play(0, 13, rate=2.0), lambda p, live, s: p.play(40, 53), lambda p, live, s: p.gap(3), lambda p, live, s: p.play(14, 20))
s, live, model, tr = watch("פיגור", jumps, gpu=True)
check("a GPU that fell behind, a video with jumps: nothing is lost, nothing twice, and all at its own time", model.batches and right(tr, (0, 20), (40, 53)), (model.batches, tr[2:]))
got = lecture("פיגור חי", behind(lambda p, talk: talk(0, 13), lambda p, talk: p.gap(3.5), lambda p, talk: talk(14, 27), lambda p, talk: p.gap(3.5), lambda p, talk: talk(28, 40)), gpu=True)
check("...and a live lecture with breaks", lecture.model.batches and [k for _, _, ks in got for k in ks] == list(range(41)) and all(-1.4 <= t - was <= 1.4 for t, was, _ in got), (lecture.model.batches, got))

# a lecture that is stopped while sound still waits
got = lecture("עצירה", lambda p, talk: (talk(0, 1), p.gap(3.5), talk(2, 3)))
check("a live lecture that is stopped: the last lines have their own times too", [k for _, _, ks in got for k in ks] == [0, 1, 2, 3] and got[-1][0] >= 9 and all(-1.4 <= t - was <= 1.4 for t, was, _ in got), got)

# when the sound was heard, from the times its buffers arrived (0.1 s each, 1000 samples a second)
steady = [(i * 100, 50 + i * 0.1) for i in range(60)]
check("sound that comes steadily is one stretch", L.sound_spans(steady, 50, 1000) == [(0, 50)], L.sound_spans(steady, 50, 1000))
late = [(k, max(x, 53.0) if x >= 51 else x) for k, x in steady]
check("buffers that are only late, and then come together (a busy computer), are no break", L.sound_spans(late, 50, 1000) == [(0, 50)], L.sound_spans(late, 50, 1000))
broken = [(k, x + (5 if k >= 2000 else 0) + (7 if k >= 4000 else 0)) for k, x in steady]
got = L.sound_spans(broken, 50, 1000)
check("two breaks are two new times", [k for k, _ in got] == [0, 2000, 4000] and abs(got[1][1] - 57) < 0.01 and abs(got[2][1] - 66) < 0.01, got)


def reports(*rows):
    """A player that reported these: (time of day, place, playing, speed)."""
    c = L.YtClock()
    c.anchors.extend(rows)
    return c


stop = reports((100, 0, True, 1.0), (110, 10, False, 1.0), (111.2, 10, True, 1.0), (112.2, 11, True, 1.0))
check("a stop of more than a second is a stop, a shorter one is not", stop.breaks(100, 115) == [110, 111.2]
      and reports((100, 0, True, 1.0), (110, 10, False, 1.0), (110.6, 10, True, 1.0), (111.6, 11, True, 1.0)).breaks(100, 115) == [], stop.breaks(100, 115))
done = L.Coverage([[0, 20], [40, 50]])
check("what is left of a part: an overlap of a second is only the reports being a little off", (done.left(19, 30), done.left(10, 45), done.left(5, 15)) == ([(19, 30)], [(20, 40)], []),
      (done.left(19, 30), done.left(10, 45), done.left(5, 15)))
fast = L.video_parts(reports((100, 10, True, 2.0), (105, 20, True, 2.0), (110, 30, True, 2.0)), done, [(0, 100)], 10000, 1000)
check("double speed: 10 seconds of the video that were heard are 5 seconds of sound", fast == [(5000, 10000, 105.0)], fast)

# ------------------------------------------------------------------------------- 9. the reports come from the page
server = L.AppServer()
server.start()
app.url = server.url.rstrip("/") + "/"


def post(d):
    q = urllib.request.Request(app.url + "api/place", json.dumps(d).encode(), {"Content-Type": "application/json", "X-BZM": "1"})
    with urllib.request.urlopen(q, timeout=10) as r:
        return r.status


got = []


def from_page(p, live, s):
    got.append((post({"yt": True, "id": VID, "pos": 42, "playing": False, "title": "מהדף", "duration": 600}), live.clock.last_pos, s.title))
    got.append((post({"yt": True, "id": "zzzzzzzzzzz", "pos": 7, "playing": True, "title": "הסרטון הקודם"}), live.clock.last_pos, s.title))
    got.append((post({"pos": 9, "paused": False}), live.clock.last_pos, s.title))


s, live, model, tr = watch("מהדף", from_page)
check("a report of the page reaches the lecture", got[0] == (204, 42.0, "מהדף"), got)
check("...a late one of the video before it does not, nor one of a recording's player", got[1:] == [(204, 42.0, "מהדף")] * 2, got)
check("nothing went wrong on the way", not os.path.exists(L.ERROR_LOG), os.path.exists(L.ERROR_LOG) and open(L.ERROR_LOG, encoding="utf-8").read()[-600:])

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.stdout.flush()
os._exit(1 if fails else 0)
