"""Slides in a live lecture and in a YouTube video, the GPU's fast mode, and a quarter of an hour of silence (System/Program/live_transcribe.py,
run_live with ScreenWatcher). No real screen, windows, model, sound card, GPU or YouTube: the test shows pictures on a made-up screen, one look at
a time, and the time of day moves only when the test moves it. What SlideJudge keeps is in test_slides, a real capture in
test_smooth_capture. Any OS, about 40 seconds:
  python3 tools/test_live_slides.py"""
import os
import re
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), BZM_NO_BROWSER="1", LT_SMOOTH_CAPTURE="0")
os.environ.pop("LT_MONITOR", None)
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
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


def until(what, sec=20):
    end = time.time() + sec
    while time.time() < end and not what():
        time.sleep(0.005)
    return bool(what())


class Clock:
    """The time module, with a time of day that only the test moves."""
    at, lock = time.time(), threading.Lock()

    def __getattr__(self, name):
        return getattr(time, name)

    def time(self):
        return Clock.at

    @staticmethod
    def move(sec):
        with Clock.lock:
            Clock.at += sec


# ---- the made-up screen
W, H, CELL = 640, 400, 16


def paint(cells):
    """25 x 40 grey squares -> a picture of the screen (BGRA)."""
    big = np.repeat(np.repeat(np.asarray(cells, np.uint8), CELL, 0), CELL, 1)
    return np.dstack([big, big, big, np.full_like(big, 255)])


def slide(k):
    return paint(np.random.default_rng(k).integers(0, 2, (H // CELL, W // CELL)) * 200 + 30)


def board(cells):
    """A white board with this many written squares (1000 is all of it)."""
    a = np.full(1000, 230)
    a[:cells] = 20
    return paint(a.reshape(H // CELL, W // CELL))


class Screen:
    """What is on the screen. by_look: the capture waits until the test lets it look once more (look)."""
    now, by_look, allowed, asked, taken, fail, areas = slide(0), True, 0, 0, 0, 0, []
    cond = threading.Condition()

    @classmethod
    def grab(cls, area):
        with cls.cond:
            cls.asked += 1
            cls.cond.notify_all()
            cls.cond.wait_for(lambda: not cls.by_look or cls.allowed > 0 or (L.APP.session is not None and L.APP.session.stop.is_set()), 30)
            cls.allowed = max(0, cls.allowed - 1)
            cls.taken += 1
            cls.areas.append(dict(area))
            if cls.fail:
                cls.fail -= 1
                raise OSError("the screen is busy")
            x, y = area["left"], area["top"]
            a = cls.now[y:y + area["height"], x:x + area["width"]]
        return types.SimpleNamespace(bgra=a.tobytes(), width=a.shape[1], height=a.shape[0], size=(a.shape[1], a.shape[0]), rgb=a[:, :, 2::-1].tobytes())


class FakeMss:
    monitors = [{"left": 0, "top": 0, "width": W, "height": H}] * 2

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def grab(self, area):
        return Screen.grab(area)


fake = types.ModuleType("mss")
fake.MSS, fake.tools = FakeMss, types.ModuleType("mss.tools")
sys.modules.update({"mss": fake, "mss.tools": fake.tools})


def look(times=1, step=3, show=None):
    """Hevanti looks at the screen this many times, `step` seconds apart, and is done with each look."""
    if show is not None:
        Screen.now = show
    for _ in range(times):
        until(lambda: Screen.asked > Screen.taken)
        Clock.move(step)
        with Screen.cond:
            n = Screen.taken
            Screen.allowed = 1
            Screen.cond.notify_all()
        until(lambda: Screen.taken > n and Screen.asked > Screen.taken)


# ---- the sound, the model
SR, BLOCK = 16000, 1600


class Speakers:
    now = None

    def __init__(self, q):
        self.q, self.gen, self.sr, self.ch, self.name, self.loops = q, 0, SR, 1, "רמקולים", 0
        Speakers.now = self

    def open(self):
        self.gen += 1

    def alive(self):
        self.loops += 1   # (the lecture's loop asks once every time around)
        return True

    def close(self):
        pass


def around(times=3):
    """Until the lecture's loop went around this many times (sound of speakers that are gone wakes it and is thrown away)."""
    sp = Speakers.now
    for _ in range(times):
        n = sp.loops
        sp.q.put((-1, 0.0, b""))
        until(lambda: sp.loops > n)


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
    """A numbered line for each piece. takes: the seconds that the next piece takes."""

    def __init__(self):
        self.beams, self.takes = [], 0

    def transcribe(self, audio, **kw):
        self.beams.append(kw.get("beam_size"))
        Clock.move(self.takes)
        seg = type("Seg", (), {})()
        seg.text, seg.start = f"שורה {len(self.beams)}", 0.0
        return iter([seg]), None


L.time = Clock()
L._ensure_packages = lambda *a, **k: None
L.DRAFTS, L.MEDIA_STATUS, L.KEEP_LATE = False, "", False
L.AudioInput, L.DefaultSpeakers, L.PauseHotkey = Speakers, Default, NoHotkey
L.media_status_loop = lambda: None
L.start_quick_draft = lambda slot: None
L.MIN_CHUNK_S = L.GPU_MIN_CHUNK_S = 2
L.MAX_CHUNK_S = L.GPU_MAX_CHUNK_S = 4
L.IDLE_FLUSH_S = L.TAIL_BUDGET_S = 10 ** 6
L.SCREEN_CHECK_S, L.YT_SETTLE_S, L.SUGGEST_POLL_S = 0.01, 0.01, 0.02
windows = []   # the windows on the made-up screen: (title, program, rectangle), the top one first
L._visible_windows = L.visible_windows = lambda: list(windows)
read_soon, logged = [], []
L.ocr_add = lambda path, *a: read_soon.append(path)
L.log = lambda msg: logged.append(str(msg))
L.ERROR_LOG = os.path.join(TMP, "err.txt")
app, VID = L.APP, "abcdefghijk"
capture = L.capture_control()


def errors():
    return open(L.ERROR_LOG, encoding="utf-8").read() if os.path.exists(L.ERROR_LOG) else ""


def lecture(course, during, gpu=False, slides=True, yt=False, first=None, stop=None, choose=None):
    """One lecture, or a video: during(session, live, model), and it is stopped. Returns (session, live, model, the transcript's lines)."""
    model = Whisper()
    del logged[:], read_soon[:], windows[:]
    if os.path.exists(L.ERROR_LOG):
        os.remove(L.ERROR_LOG)
    L.SCREEN_ENABLED, L.MEDIA_STATUS = slides, ""
    Clock.at = time.time()   # (the lecture's own start is the real time)
    capture.update(dict({"mode": "screen", "window": "", "region": None, "blur": []}, **(choose or {})))
    Screen.now, Screen.by_look, Screen.allowed, Screen.asked, Screen.taken, Screen.fail, Screen.areas = slide(0) if first is None else first, not yt, 0, 0, 0, 0, []
    L.get_model = lambda lang, stub_av=False: (model, 5 if gpu else 1, "test GPU" if gpu else "test CPU")
    if course:
        L.create_course(course)
    s = app.start("live", "he", L.run_live, "he", course, course=course or L.NO_COURSE,
                  **({"yt": {"id": VID, "url": "https://www.youtube.com/watch?v=" + VID, "start": 0}} if yt else {}))
    until(lambda: s.ready and app.live is not None and hasattr(s, "watcher"))
    live = app.live
    try:
        during(s, live, model)
    finally:
        app.command(dict(stop or {}, action="stop"))
        with Screen.cond:
            Screen.cond.notify_all()
        s.thread.join(30)
    lines = []
    if s.transcript and os.path.isfile(s.transcript):
        with open(s.transcript, encoding="utf-8") as f:
            lines = f.read().splitlines()
    return s, live, model, lines


def folder(s):
    return os.path.join(os.path.dirname(s.transcript), L.SLIDES_NAME)


def pictures(s):
    d = folder(s)
    return sorted(os.listdir(d)) if os.path.isdir(d) else []


def like(s, name, picture, part=None):
    """Whether the saved picture (JPEG) shows this one. part: only (top, bottom, left, right) of it."""
    with Image.open(os.path.join(folder(s), name)) as im:
        a = np.asarray(im.convert("RGB")).astype(int)
    b = picture[:, :, 2::-1].astype(int)
    if part:
        a, b = a[part[0]:part[1], part[2]:part[3]], b[part[0]:part[1], part[2]:part[3]]
    return a.shape == b.shape and float(np.abs(a - b).mean()) < 12


def shows(s, pics):
    """The saved pictures are exactly these, in this order."""
    names = pictures(s)
    return len(names) == len(pics) and all(like(s, n, p) for n, p in zip(names, pics))


SHOT = re.compile(r"\[(\d\d:\d\d:\d\d) \| \+(\d+:\d\d:\d\d)\] \[צילום מסך: " + L.SLIDES_NAME + r"/([\w\-]+\.jpg)\]$")


def shot_lines(lines):
    return [m.groups() for m in map(SHOT.match, lines) if m]


# ------------------------------------------------------------------------------- 1. slides in a live lecture
seen = {}


def three_slides(s, live, model):
    look(5)
    seen["first"] = (live.shot, len(pictures(s)))
    look(5, show=slide(1))
    look(5)
    look(1, show=slide(2))   # (on the screen for one look only)
    look(6, show=slide(3))
    look(6, show=slide(1))


s, live, model, tr = lecture("שקפים", three_slides)
rows = shot_lines(tr)
check("a live lecture: every new slide is saved once, not one that was gone at once, nor one that comes back", shows(s, [slide(0), slide(1), slide(3)]), pictures(s))
check("...each has a line in the transcript, with its time and the name of its file", [r[2] for r in rows] == pictures(s) and all(r[2] == r[0].replace(":", "-") + ".jpg" for r in rows)
      and [r[1] for r in rows] == sorted(r[1] for r in rows), tr)
rel = f"{L.lib_rel(os.path.dirname(s.transcript))}/{L.SLIDES_NAME}/"
check("...a question gets the newest one", seen["first"][1] == 1 and seen["first"][0][1] == rel + rows[0][2] and live.shot[1] == rel + rows[-1][2], (seen, live.shot))
check("...each is read for its words", [os.path.basename(p) for p in read_soon] == pictures(s), read_soon)
check("...and the lecture says how many were saved", s.saved["slides"] == 3 and "צילומי מסך שנשמרו: 3" in logged, (s.saved, logged))


def writing(s, live, model):
    look(5)
    look(5, show=board(60))            # 6% was written
    seen["soon"] = len(pictures(s))
    look(5, step=12)
    seen["later"] = len(pictures(s))
    look(4, show=board(80))            # 2% more
    seen["little"] = len(pictures(s))
    look(6, show=slide(5))             # and the lecturer moved on


s, live, model, tr = lecture("לוח", writing, first=board(0))
check("writing on the board: not photographed at every word, but once it stood for a while", [seen[k] for k in ("soon", "later", "little")] == [1, 2, 2], seen)
check("...and the full board is saved when it is erased", shows(s, [board(0), board(60), board(80), slide(5)]), pictures(s))
s, live, model, tr = lecture("סוף", lambda s, live, m: (look(5), look(4, show=board(20))), first=board(0))
check("the lecture is stopped with something on the board that was not saved: it is saved, and its line is before the end",
      shows(s, [board(0), board(20)]) and len(shot_lines(tr)) == 2 and tr[-1].startswith("# סוף") and s.saved["slides"] == 2, (pictures(s), tr))
s, live, model, tr = lecture("נמחקה", lambda s, live, m: (look(3), seen.update(there=(folder(s), pictures(s)))), stop={"discard": True})
check("a lecture that is stopped and deleted leaves no pictures", len(seen["there"][1]) == 1 and not os.path.exists(seen["there"][0]) and not s.saved, (seen["there"], s.saved))


def paused(s, live, model):
    look(4)
    app.command({"action": "capture_pause", "on": True})
    with Screen.cond:   # the look that was already waiting is over, and after it nothing is looked at
        Screen.allowed = 1
        Screen.cond.notify_all()
    until(lambda: Screen.asked == Screen.taken)
    time.sleep(0.2)
    seen["quiet"] = Screen.asked == Screen.taken
    Screen.now = slide(7)
    Clock.move(60)
    time.sleep(0.1)
    seen["in pause"] = len(pictures(s))
    app.command({"action": "capture_pause", "on": False})
    look(5)
    seen["after"] = len(pictures(s))
    look(5, show=slide(8))


s, live, model, tr = lecture("השהיה", paused)
check("paused (Ctrl+Alt+P): the screen is not looked at, and nothing is saved", seen["quiet"] and seen["in pause"] == 1, seen)
check("...what was on the screen when it goes on is not saved, the next slide is", seen["after"] == 1 and shows(s, [slide(0), slide(8)]), (seen, pictures(s)))


def paused_at_the_end(s, live, model):
    look(5)
    look(4, show=board(20))
    app.command({"action": "capture_pause", "on": True})


s, live, model, tr = lecture("השהיה בסוף", paused_at_the_end, first=board(0))
check("...and a lecture that ends while it is paused saves no last picture", shows(s, [board(0)]), pictures(s))
s, live, model, tr = lecture("אחרי השהיה", lambda s, live, m: look(3))
check("the next lecture is photographed again", shows(s, [slide(0)]) and not capture.paused, pictures(s))


def question(s, live, model):
    look(4)
    look(1, show=slide(4))
    seen["q"] = [app.command({"action": "snap_question"}), app.command({"action": "snap_question"})]
    look(1)
    seen["snap"] = len(pictures(s))
    look(5)


s, live, model, tr = lecture("שאלה", question)
check("a question begins on a slide that just came up: it is saved at once, and only once", seen["q"] == [{"ok": True}, {"ok": True, "skipped": True}]
      and seen["snap"] == 2 and shows(s, [slide(0), slide(4)]), (seen["q"], seen["snap"], pictures(s)))

# ------------------------------------------------------------------------------- 2. what must not be in a picture
QUARTER, REST = (0, H // 2, 0, W // 2), (H // 2, H, 0, W)
if os.name == "nt":   # (the windows of other programs are known only in Windows)
    grey = np.full((H, W, 4), 128, np.uint8)

    def ai_window(s, live, model):
        windows[:] = [("שיחה - Claude", "claude.exe", (0, 0, W // 2, H // 2)), ("Zoom Meeting", "zoom.exe", (0, 0, W, H))]
        look(4)
        pic = slide(0)
        pic[:H // 2, :W // 2] = slide(9)[:H // 2, :W // 2]   # (the answer in Claude's window goes on)
        look(6, show=pic)

    s, live, model, tr = lecture("חלון AI", ai_window)
    names = pictures(s)
    check("an AI's window over the lecture is painted grey in the picture", bool(names) and like(s, names[0], grey, QUARTER) and like(s, names[0], slide(0), REST), names)
    check("...and an answer being written in it is not a new slide", len(names) == 1, names)

    def broken_mask(s, live, model):
        look(1)
        L.mask_windows = lambda *a: 1 / 0
        look(4, show=slide(1))
        L.mask_windows = real_mask
        seen["skipped"], seen["told"] = len(pictures(s)), any("להסתיר את חלונות" in x for x in logged)
        look(5)

    real_mask = L.mask_windows
    s, live, model, tr = lecture("הסתרה נכשלה", broken_mask)
    check("the windows cannot be hidden for a moment: nothing is saved meanwhile, and then it goes on", seen["skipped"] == 1 and not seen["told"]
          and shows(s, [slide(0), slide(1)]) and errors().count("ZeroDivisionError: ") == 4, (seen, pictures(s), errors()[-300:]))

    def no_mask(s, live, model):
        look(1)
        L.mask_windows = lambda *a: 1 / 0
        look(5, show=slide(1))
        L.mask_windows = real_mask

    s, live, model, tr = lecture("בלי הסתרה", no_mask)
    check("...five times in a row: the student is told what to do", sum("להסתיר את חלונות" in x for x in logged) == 1, logged)


s, live, model, tr = lecture("טשטוש", lambda s, live, m: look(4), choose={"blur": [[0, 0, 0.5, 0.5]]})
names = pictures(s)
check("a part that the student chose to hide is not readable in the picture, the rest is", len(names) == 1 and not like(s, names[0], slide(0), QUARTER) and like(s, names[0], slide(0), REST), names)


def one_window(s, live, model):
    app.command({"action": "capture_set", "mode": "window", "window": "מצגת הרצאה"})
    with Screen.cond:   # (the look that was already waiting, of the whole screen)
        Screen.now = np.zeros_like(Screen.now)
        Screen.allowed = 1
        Screen.cond.notify_all()
    until(lambda: not capture.found)
    Screen.now = slide(6)
    time.sleep(0.1)
    seen["no window"] = (pictures(s), capture.found, Screen.asked == Screen.taken)
    windows[:] = [("מצגת הרצאה", "powerpnt.exe", (160, 80, 480, 320))]
    look(4)
    seen["found"] = capture.found


s, live, model, tr = lecture("חלון אחד", one_window)
names = pictures(s)
check("one window was chosen and it is not on the screen: nothing is photographed, never the whole screen instead", seen["no window"] == ([], False, True), seen["no window"])
check("...when it is there, only it is photographed", len(names) == 1 and like(s, names[0], slide(6)[80:320, 160:480]) and seen["found"], (names, Screen.areas[-1:]))
s, live, model, tr = lecture("נעול", lambda s, live, m: (look(4), look(5, show=slide(2))), first=np.zeros((H, W, 4), np.uint8))
check("a locked (black) screen is not a slide", shows(s, [slide(2)]) and len(shot_lines(tr)) == 1, pictures(s))

# ------------------------------------------------------------------------------- 3. the screen cannot be photographed


def busy(s, live, model):
    look(4)
    Screen.fail = 2
    look(2, show=slide(1))
    look(5)


s, live, model, tr = lecture("תקלה", busy)
check("a look at the screen fails: the next ones go on", shows(s, [slide(0), slide(1)]) and errors().count("OSError: ") == 2 and tr[-1].startswith("# סוף"), (pictures(s), errors()[-300:]))


def say(sec=3.2):
    """A sentence and a pause in the lecture, a tenth of a second at a time: each was read before the next."""
    sp = Speakers.now
    for i in range(int(round(sec * SR / BLOCK))):
        on = i * BLOCK / SR < sec - 0.4
        a = (np.random.default_rng(i).normal(0, 0.15 if on else 0, BLOCK).clip(-1, 1) * 32767).astype(np.int16)
        sp.q.put((sp.gen, Clock.at, a.tobytes()))
        Clock.move(BLOCK / SR)
        until(lambda: sp.q.qsize() == 0)


sys.modules["mss"] = None   # (importing it fails)
s, live, model, tr = lecture("בלי צילום", lambda s, live, m: (until(lambda: not s.watcher.is_alive()), say(), say()))
sys.modules["mss"] = fake
check("no pictures at all on this computer: the lecture is transcribed as usual, and the student is told", len([x for x in tr if "שורה" in x]) >= 1 and tr[-1].startswith("# סוף")
      and any("צילום מסך לא זמין" in x for x in logged) and s.saved["slides"] == 0, (tr, logged))

# ------------------------------------------------------------------------------- 4. the course, from the first slide
for name in ("תורת הגרפים", "כימיה אורגנית"):
    L.create_course(name)
L.slide_text = lambda path: "מבוא\nתורת הגרפים\nהרצאה 1"
s, live, model, tr = lecture("", lambda s, live, m: (look(2), until(lambda: s.suggest)))
check("a lecture with no course: the first slide names one, and it is offered and not chosen", (s.suggest or {}).get("course") == "תורת הגרפים" and s.suggest.get("why") == "slide"
      and s.course == L.NO_COURSE and not s.pending_course, (s.suggest, s.course))
s, live, model, tr = lecture("כימיה אורגנית", lambda s, live, m: (look(2), time.sleep(0.2)))
check("...a lecture that has a course gets no offer", not s.suggest and s.course == "כימיה אורגנית", s.suggest)

# ------------------------------------------------------------------------------- 5. slides in a YouTube video
PLAYER = (100, 80, 420, 260)   # left, top, width, height
L.screen_rect = lambda view: dict(zip(("left", "top", "width", "height"), PLAYER)) if view else None
real_look, looks = L.yt_look, [0]


def counted(*a):
    try:
        return real_look(*a)
    finally:
        looks[0] += 1


L.yt_look = counted


class Player:
    """The video in Hevanti's page: every 10 seconds of it are another slide."""

    def __init__(self, live):
        self.live, self.pos = live, 0.0

    def report(self, playing=True, **more):
        self.live.clock.set(dict({"pos": self.pos, "playing": playing, "rate": 1.0, "title": "מבוא", "duration": 600.0, "visible": True, "view": {"x": 1}}, **more))

    def watch(self, first, last, playing=True, **more):
        self.pos = float(first)
        for _ in range(last - first):
            Screen.now = slide(100 + int(self.pos) // 10)
            self.report(playing, **more)
            n = looks[0]
            until(lambda: looks[0] >= n + 3)
            Clock.move(1)
            self.pos += 1 if playing else 0
        self.report(False)
        n = looks[0]
        until(lambda: looks[0] >= n + 2)


def in_player(k):
    x, y, w, h = PLAYER
    return slide(100 + k)[y:y + h, x:x + w]


def yt_lines(lines):
    out = []
    for x in lines:
        m = re.match(r"\[(\d+):(\d\d):(\d\d)\] \[צילום מסך: " + L.SLIDES_NAME + r"/([\w\-]+\.jpg)\]$", x)
        if m:
            out.append((int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)), m.group(4)))
    return out


def shown(s, tr, ks):
    """The transcript lists the slides ks (numbers of 10 seconds), each at its time in the video, with its picture."""
    rows = yt_lines(tr)
    return len(rows) == len(ks) == len(pictures(s)) and all(0 <= t - 10 * k <= 6 and like(s, n, in_player(k)) for (t, n), k in zip(rows, ks))


s, live, model, tr = lecture("סרטון", lambda s, live, m: Player(live).watch(0, 40), yt=True)
s1 = s
check("a video: every slide is saved once, only the player's part of the screen, at the time of the video", shown(s, tr, [0, 1, 2, 3]), (yt_lines(tr), pictures(s)))
check("...and the lecture says how many", s.saved["slides"] == 4, s.saved)


def again(s, live, model):
    p = Player(live)
    p.watch(0, 30)
    seen["yt"] = len(pictures(s))
    p.watch(5, 28)
    seen["yt again"] = len(pictures(s))
    p.watch(0, 28)
    seen["yt from 0"] = len(pictures(s))
    p.watch(60, 70)
    p.watch(40, 50)


s, live, model, tr = lecture("סרטון שוב", again, yt=True)
check("a part watched again is not photographed again", seen["yt"] == seen["yt again"] == 3, seen)
check("...nor its first slide, when the student goes back to the very beginning", seen["yt from 0"] == 3, seen)
check("...and after a jump back the slides are listed in the video's order", shown(s, tr, [0, 1, 2, 4, 6]), yt_lines(tr))


def not_seen(s, live, model):
    p = Player(live)
    p.watch(0, 10)
    p.watch(12, 18, playing=False)
    p.watch(20, 30, visible=False)
    seen["hidden"] = len(pictures(s))
    p.watch(23, 28)


s, live, model, tr = lecture("סרטון מוסתר", not_seen, yt=True)
check("a video that is paused, or that is not in view, is not photographed", seen["hidden"] == 1, seen)
check("...and what was not in view is, once it is played in view", shown(s, tr, [0, 2]), (yt_lines(tr), pictures(s)))
s, live, model, tr = lecture("מסך מלא", lambda s, live, m: Player(live).watch(0, 10, full=True), yt=True)
check("a video in full screen: the whole screen is photographed", len(pictures(s)) == 1 and like(s, pictures(s)[0], slide(100)), pictures(s))
before = pictures(s1)
s, live, model, tr = lecture("סרטון", lambda s, live, m: (Clock.move(86400), Player(live).watch(5, 50)), yt=True)
new = [(t, n) for t, n in yt_lines(tr) if n not in before]
check("the video on another day: what was seen then is not photographed again, a new slide is", len(yt_lines(tr)) == len(before) + len(new) and all(t >= 36 for t, _ in new)
      and [like(s, n, in_player(4)) for _, n in new].count(True) == 1, (yt_lines(tr), before))

# ------------------------------------------------------------------------------- 6. a GPU that falls behind: the fast mode
FAST, FULL = "מצב מהיר", "דיוק מלא"


def pieces(model, takes):
    """One piece of the lecture after another; each takes this many seconds to transcribe."""
    for sec in takes:
        model.takes, n = sec, len(model.beams)
        while len(model.beams) == n:
            say(0.8 if len(model.beams) else 3.2)
    model.takes = 0


def notes(lines):
    return [w for x in lines for w in (FAST, FULL) if w in x]


def spoken(lines):
    return [int(m.group(1)) for m in (re.search(r"\] שורה (\d+)$", x) for x in lines) if m]


def slow_once(s, live, model):
    pieces(model, [0, 12])
    until(lambda: live.fast or len(live.all) >= 3)
    pieces(model, [0])
    seen["fast"] = live.fast
    pieces(model, [6, 0, 0])
    seen["still"] = list(model.beams)
    pieces(model, [0, 0, 0])
    seen["over"] = live.fast


s, live, model, tr = lecture("כרטיס מסך", slow_once, gpu=True, slides=False)
check("a GPU falls 12 seconds behind: the next pieces are done the fast way", seen["still"][:3] == [5, 5, 1] and seen["fast"], (seen, tr))
check("...until three pieces in a row were on time (one that was late starts the count again)", model.beams[:9] == [5, 5, 1, 1, 1, 1, 1, 5, 5] and not seen["over"], model.beams)
check("...the transcript says so, the student is told once, and no piece is lost", notes(tr) == [FAST, FULL] and sum("עובר למצב מהיר" in x for x in logged) == 1
      and spoken(tr) == list(range(1, len(model.beams) + 1)), (tr, logged))
s, live, model, tr = lecture("כרטיס מסך איטי", lambda s, live, m: pieces(m, [12, 0, 0, 0, 12, 0, 0, 0, 0, 0]), gpu=True, slides=False)
check("...after the second time it stays fast until the lecture ends", model.beams[:10] == [5, 1, 1, 1, 5, 1, 1, 1, 1, 1] and notes(tr) == [FAST, FULL, FAST]
      and sum("עובר למצב מהיר" in x for x in logged) == 1, (model.beams, notes(tr)))
s, live, model, tr = lecture("מעבד", lambda s, live, m: pieces(m, [12, 12, 0]), slides=False)
check("with no GPU there is no fast mode", set(model.beams) == {1} and not notes(tr) and not live.fast, (model.beams, tr))

# ------------------------------------------------------------------------------- 7. a quarter of an hour of silence
MIN, idle = 60, {}


def asked(live):
    around()
    return live.info.get("idle_ask")


def spoke(live, model):
    """The lecturer says something, and all of it is in the transcript."""
    pieces(model, [0])
    L.IDLE_FLUSH_S = 0.05
    until(lambda: live.pending_s == 0)
    L.IDLE_FLUSH_S = 10 ** 6
    around()


def silence(s, live, model):
    n = app.idle_n
    spoke(live, model)
    Clock.move(14 * MIN)
    idle["14"] = asked(live)
    Clock.move(2 * MIN)
    idle["16"], idle["n"] = asked(live), app.idle_n - n
    Clock.move(5 * MIN)
    idle["21"], idle["once"] = asked(live), (app.idle_n - n, sum("כבר רבע שעה" in x for x in logged))
    idle["runs"] = not s.stop.is_set() and not s.done
    app.command({"action": "idle_continue"})
    idle["continue"] = asked(live)
    Clock.move(14 * MIN)
    idle["continue 14"] = asked(live)
    Clock.move(2 * MIN)
    idle["continue 16"], idle["n2"] = asked(live), app.idle_n - n
    spoke(live, model)
    idle["speech"] = asked(live)


s, live, model, tr = lecture("שקט", silence, slides=False)
check("nothing is heard for a quarter of an hour: the student is asked whether the lecture is over, not before", idle["14"] is None and idle["16"] == L.IDLE_NOTICE and idle["n"] == 1, idle)
check("...once, and Hevanti does not stop by itself", idle["21"] == L.IDLE_NOTICE and idle["once"] == (1, 1) and idle["runs"], idle)
check("...'keep recording': asked again only after another quarter of an hour", idle["continue"] is None and idle["continue 14"] is None and idle["continue 16"] == L.IDLE_NOTICE and idle["n2"] == 2, idle)
check("...and the question goes when the lecturer speaks again", idle["speech"] is None, idle)


def not_silent(s, live, model):
    Clock.move(16 * MIN)
    L.MEDIA_STATUS = "Playing"
    idle["plays"] = asked(live)
    L.MEDIA_STATUS = ""
    idle["from the start"] = asked(live)
    app.command({"action": "mark"})
    idle["mark"] = asked(live)
    Clock.move(14 * MIN)
    idle["mark 14"] = asked(live)
    Clock.move(2 * MIN)
    idle["mark 16"] = asked(live)


s, live, model, tr = lecture("שקט מההתחלה", not_silent, slides=False)
check("a video that plays without a sound is still the lecture: not asked", idle["plays"] is None, idle)
check("...a lecture in which nothing was ever said is asked about too", idle["from the start"] == L.IDLE_NOTICE, idle)
check("...and a ★ counts as something that happened", idle["mark"] is None and idle["mark 14"] is None and idle["mark 16"] == L.IDLE_NOTICE, idle)


def new_slide(s, live, model):
    look(3)
    Clock.move(16 * MIN)
    idle["same slide"] = asked(live)
    look(4, show=slide(1))
    idle["slide"] = asked(live)


s, live, model, tr = lecture("שקט עם שקפים", new_slide)
check("...so does a new slide", idle["same slide"] == L.IDLE_NOTICE and idle["slide"] is None, idle)


def quiet_video(s, live, model):
    p = Player(live)
    p.report()
    Clock.move(5)
    p.report(False)
    Clock.move(40 * MIN)
    idle["video"] = asked(live)


s, live, model, tr = lecture("סרטון שקט", quiet_video, slides=False, yt=True)
check("a video that was left paused: not asked", idle["video"] is None, idle)

print("\n" + ("all passed" if not fails else f"{len(fails)} failed: {fails}"))
sys.stdout.flush()
os._exit(1 if fails else 0)
