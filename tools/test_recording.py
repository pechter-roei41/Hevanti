"""A recorded lecture, from the file to the player (System/Program/live_transcribe.py: run_recording, Recording,
transcribe_worker, the player page), with no model: a real WAV file of made-up speech and silence, a made-up Whisper.
It checks that the recording is cut into blocks, that the block you are watching is transcribed first, that silence costs
no call, that the lines come out in order with the right times, what the player is given (the state, the sound), what
the AI is told about where you are, that a finished recording is not transcribed twice, and - with a browser, when there
is one - that the player page shows it. Needs PyAV and faster-whisper (the way recordings are read); about 25 seconds:
  python3 tools/test_recording.py"""
import builtins
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.request
import wave

try:
    import av  # noqa: F401
    import numpy as np
    from faster_whisper.audio import decode_audio  # noqa: F401
except ImportError:
    print("skipped: PyAV / faster-whisper not installed")
    sys.exit(1 if os.environ.get("GITHUB_ACTIONS") else 0)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), BZM_NO_BROWSER="1")
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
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
rng = np.random.default_rng(2)


def speech(sec):
    return (rng.normal(0, 0.15, int(sec * SR)).clip(-1, 1) * 32767).astype(np.int16)


def silence(sec):
    return np.zeros(int(sec * SR), dtype=np.int16)


# 40 seconds: speech, a short pause, speech, a long silence (a whole block of it), speech
clip = np.concatenate([speech(8), silence(3), speech(8), silence(12), speech(9)])
vids = os.path.join(TMP, "videos")
os.makedirs(vids)
wav = os.path.join(vids, "שיעור בבדיקה.wav")
with wave.open(wav, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(clip.tobytes())
DURATION = len(clip) / SR


class FakeWhisper:
    """Two sentences for every block with speech in it, at 0.5 s and at the middle of the block."""

    def __init__(self):
        self.calls, self.delay = [], 0.0

    def transcribe(self, audio, **kw):
        time.sleep(self.delay)
        a = np.asarray(audio, dtype=np.float32)
        self.calls.append({"sec": len(a) / SR, "rms": float(np.sqrt(np.mean(a ** 2)))})
        n = len(self.calls)

        class Seg:
            pass
        out = []
        for k, st in enumerate((0.5, len(a) / SR / 2)):
            s = Seg()
            s.text, s.start = f" משפט {n}.{k + 1} ", st
            out.append(s)
        return iter(out), None


model, loads, order = FakeWhisper(), [], []


def get_model(lang, stub_av=False):
    loads.append(lang)
    time.sleep(0.8)   # (the real one takes seconds: the student is already watching)
    return model, 1, "fake CPU"


L.get_model = get_model
L._ensure_packages = lambda *a, **k: None
L.SCREEN_ENABLED = False
L.BLOCK_S = {"cpu": 12, "gpu": 12}
orig_claim = L.Recording.claim_block


def claim(self):
    i = orig_claim(self)
    order.append(i)
    return i


L.Recording.claim_block = claim
app = L.APP if getattr(L, "APP", None) is not None else L.App()
L.APP = app
L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"   # (no model here: the pages are not on the first-run download step)
srv = L.AppServer()
assert srv.start()
base = srv.url.rstrip("/")
app.url = base + "/"
C = "קורס הקלטות"
L.create_course(C)


def get(path):
    with urllib.request.urlopen(base + path, timeout=10) as r:
        return r.status, r.headers.get("Content-Type", ""), r.read()


def post(path, d):
    q = urllib.request.Request(base + path, json.dumps(d).encode(), {"Content-Type": "application/json", "X-BZM": "1"})
    with urllib.request.urlopen(q, timeout=10) as r:
        return r.status


def wait(cond, secs=60):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.1)
    return False


# ---------------------------------------------------------------------------------------- the first time: a transcript
s = app.start("rec", "he", L.run_recording, wav, "he", C, title="שיעור בבדיקה", course=C)
check("the recording opens", wait(lambda: app.rec is not None and s.ready, 20), s.error)
rec = app.rec
check("it is as long as the file", abs(rec.duration - DURATION) < 1.0, (rec.duration, DURATION))
rec.set_place({"pos": 36.0, "paused": False})   # the student is already watching the end: that block goes first
check("it is done", wait(lambda: rec.complete() and rec.phase == "done", 60), (rec.phase, rec.progress(), rec.error))
blocks = rec.blocks
check("it is cut into blocks (each in a quiet moment)", len(blocks) >= 3 and abs(blocks[-1][1] - DURATION) < 1.5 and all(a[1] == b[0] for a, b in zip(blocks, blocks[1:])), blocks)
last = len(blocks) - 1
check("the part being watched is transcribed first", order and order[0] == last, (order, blocks))
check("a block of silence costs no call", all(c["rms"] > L.SILENCE_RMS for c in model.calls) and len(model.calls) < len(blocks), (len(model.calls), len(blocks), [round(c['rms'], 4) for c in model.calls]))
items = [(t, v) for t, k, v in rec.items() if k == "say"]
check("the lines are in order, inside the recording", [t for t, _ in items] == sorted(t for t, _ in items) and all(0 <= t <= DURATION for t, _ in items), items)
check("two lines for every block with speech", len(items) == 2 * len(model.calls), (len(items), len(model.calls)))
check("the transcript file: the lines with their times, and the end", os.path.isfile(rec.out_path) and L.transcript_done(rec.out_path), rec.out_path)
says, shots = L.read_transcript(rec.out_path)
check("...it reads back the same lines", [x for _, x in says] == [v for _, v in items] and all(abs(a[0] - b[0]) <= 1 for a, b in zip(says, items)), (says[:2], items[:2]))
check("the course holds it", os.path.dirname(rec.out_path).startswith(L.course_dir(C)), rec.out_path)

# ---------------------------------------------------------------------------------------- what the player and the AI get
st = json.loads(get("/api/state?rev=-1")[2])
check("the player's state: title, length, all lines, done", st["title"] == rec.stem and abs(st["duration"] - DURATION) < 1 and st["complete"]
      and len(st["lines"]) == len(items) and st["phase"] == "done", {k: st[k] for k in ("title", "duration", "complete", "phase")})
check("...the green parts of the bar cover the whole recording", st["ready"] and abs(st["ready"][-1][1] - DURATION) < 1.5, st["ready"])
check("...nothing is sent again when nothing changed", "lines" not in json.loads(get("/api/state?rev=%d" % st["rev"])[2]))
code, ctype, body = get("/media")
check("the player gets the sound (the file itself)", code == 200 and ctype.startswith("audio/") and body == open(wav, "rb").read(), (code, ctype, len(body)))
check("the player reports where it is: the server knows", post("/api/place", {"pos": 20.0, "paused": False}) == 204 and rec.pos == 20.0 and rec.playing)
now = rec.now_text(app.url + "player")
near = [v for t, v in items if 20 - L.NOW_BEFORE_S <= t <= 20.5]
check("the AI is told where the student is, and what was said around it", "מתוך" in now and near and all(v in now for v in near[-2:]), now[:400])
check("...and that the recording is the one being watched", rec.stem in now and "צפייה בהקלטה" in now, now[:200])

# ---------------------------------------------------------- the place is kept while it plays (10.12.2026: only a jump of 5 s was kept)
rec.save(force=True)   # (saved at 20)
for t in range(21, 28):   # playing: the page reports every second, one second further each time
    post("/api/place", {"pos": float(t), "paused": False})
check("playing on from the saved place: the place is due to be saved again", rec.place_changed, (getattr(rec, "saved_pos", None), rec.pos))
post("/api/place", {"closed": True, "pos": 27.0, "paused": True})   # (pagehide: home, another screen, the window closed)
with open(rec.cache_path, encoding="utf-8") as f:
    kept = json.load(f).get("pos")
check("the player is left: the place is written at once", kept == 27.0, kept)
check("...and the player opened again in this session goes on from it", json.loads(get("/api/state?rev=-1")[2]).get("resume") == 27.0)

# ------------------------------------------------------------------------------------------------ stopping, opening again
app.command({"action": "stop"})
s.thread.join(30)
check("stopped: the last place is kept", rec.closed and os.path.isfile(rec.out_path))
before = len(model.calls)
s2 = app.start("rec", "he", L.run_recording, wav, "he", C, title="שיעור בבדיקה", course=C)
check("the same recording again: it opens", wait(lambda: app.rec is not None and app.rec is not rec and s2.ready, 20), s2.error)
rec2 = app.rec
check("...it is already transcribed: nothing is transcribed twice", rec2.complete() and len(model.calls) == before and len(loads) == 1, (before, len(model.calls), loads))
check("...it goes on from the place where the student left it", rec2.resume_at == 27.0, rec2.resume_at)
items2 = [(t, v) for t, k, v in rec2.items() if k == "say"]
check("...with the same lines (the file keeps the time to the second)", [v for _, v in items2] == [v for _, v in items]
      and all(abs(a[0] - b[0]) <= 1 for a, b in zip(items2, items)), (items2[:2], items[:2]))

# ------------------------------------------------------------------------------------------------- the player page
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None
    import _browser
    if _browser.missing("the browser part: playwright is not installed"):
        fails.append("no playwright")
if sync_playwright:
    with sync_playwright() as p:
        b = None
        for kw in ({"channel": "msedge"}, {"channel": "chrome"}, {}):
            try:
                b = p.chromium.launch(headless=True, **kw)
                break
            except Exception:
                continue
        if b is None:
            import _browser
            if _browser.missing("the player page: no browser for Playwright"):
                fails.append("no browser")
        else:
            pg = b.new_context(viewport={"width": 1100, "height": 900}, locale="he-IL").new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(base + "/player")
            pg.wait_for_function("document.querySelectorAll('#lines li:not(.empty)').length > 0", timeout=15000)
            n = pg.evaluate("document.querySelectorAll('#lines li:not(.empty)').length")
            check("the player page: every line of the transcript is there", n >= len(items), (n, len(items)))
            check("...with the recording's name", pg.evaluate("document.querySelector('#title').textContent").strip() == rec2.stem)
            first = items[0][1]
            pg.fill("#find", first)
            pg.wait_for_timeout(500)
            shown = pg.evaluate("[...document.querySelectorAll('#lines li:not(.empty)')].filter(x => x.offsetParent !== null).length")
            check("...a search shows only the lines with the word", 1 <= shown < n, (shown, n))
            check("...a mark opens 8 seconds before it", pg.evaluate("MARK_LEAD_S") == 8)
            pg.fill("#find", "")
            pg.evaluate("stopFollowing()")   # (the student scrolled away from the line being played)
            geo = pg.evaluate("""() => { const r = e => document.querySelector(e).getBoundingClientRect();
              const f = r('#find'), b = r('#follow'), t = r('section.transcript'), tl = r('.tools');
              return {find: f.width, shown: !document.querySelector('#follow').hidden, below: b.top > tl.bottom, inside: b.bottom <= t.bottom && b.top >= t.top,
                      icon: !!document.querySelector('.findWrap svg'), one: getComputedStyle(document.querySelector('#follow')).whiteSpace}; }""")
            check("...scrolled away: 'חזרה למקום שלי' floats at the bottom of the transcript, not next to the search field, which keeps its room and its magnifier (10.12.2026)",
                  geo["shown"] and geo["below"] and geo["inside"] and geo["find"] >= 150 and geo["icon"] and geo["one"] == "nowrap", geo)
            pg.click("#follow")
            check("...and it goes away when pressed", pg.evaluate("document.querySelector('#follow').hidden"))
            check("...the notice at the top is shown and closes; no ask box, a hint to the floating button instead",
                  pg.evaluate("!document.querySelector('#tip').hidden") and pg.evaluate("!document.querySelector('#askBox') && !!document.querySelector('#askHint')"))
            tip = pg.evaluate("document.querySelector('#tip .tipBody').textContent")
            check("...it says: watch in full screen, ask in the floating window (no shortcut in it, 9.12.2026)",
                  "צופים במסך מלא, שואלים דרך החלון הצף" in tip and "Ctrl" not in tip and "בלי לצאת מההרצאה" not in tip, tip)
            pg.click("#tipClose")
            check("...the notice is gone after the click", pg.evaluate("document.querySelector('#tip').hidden"))
            pg.reload(); pg.wait_for_selector("#tip")
            check("...and it comes back when the recording is opened again", pg.evaluate("!document.querySelector('#tip').hidden"))
            # the time axis (24.12.2026): three slides and a star, by mouse and by keyboard; it runs from left to right, as the video does
            half = round(DURATION / 2)

            def axis_state(route):
                q = route.fetch()
                d = q.json()
                if d.get("lines") is not None:
                    d["lines"] = sorted([x for x in d["lines"] if not x.get("img")] + [{"t": t, "img": f"{t}.jpg"} for t in (2, half, half + 12)], key=lambda x: x["t"])
                d["marks"] = [{"t": half + 6, "kind": "חשוב"}]
                route.fulfill(response=q, json=d)
            pg.route("**/api/state*", axis_state)
            pg.route("**/shots/*", lambda x: x.fulfill(status=200, content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" width="160" height="90"/>'))
            pg.reload()
            pg.wait_for_function("document.querySelectorAll('#bar .star').length === 1 && v.readyState > 0", timeout=15000)
            pg.evaluate("(window.went = [], seek = t => { went.push(Math.round(t)); }, 0)")
            ax = pg.evaluate("""[document.querySelector('#bar .ticks path').getAttribute('d').split('M').length - 1, bar.getBoundingClientRect().height,
              [...document.querySelectorAll('#barScale span')].map(x => x.textContent)[0], bar.getAttribute('role'), document.querySelector('.legend #k1').hidden]""")
            rad = pg.evaluate("['.home', '.tipX', '.btn', '#find', '#bar', '#strip'].map(s => getComputedStyle(document.querySelector(s)).borderRadius)")
            check("the player's corners: buttons and the search box 12 px, the axis straight, as in the app", rad == ["12px"] * 4 + ["0px"] * 2, rad)
            check("the axis: a line for each slide and the star, on a transcribed recording too", ax == [3, 44, "00:00:00", "slider", True], ax)
            r = pg.evaluate("(r => [r.x, r.y, r.width])(bar.getBoundingClientRect())")

            def spot(t):
                return r[0] + r[2] * t / DURATION, r[1] + 20
            pg.mouse.move(*spot(half + 2))
            tip = pg.evaluate("[document.querySelector('#barTip').hidden, document.querySelector('#barTip').textContent, !!document.querySelector('#barTip img')]")
            check("...pointing shows the time and the slide of that moment", tip[0] is False and "שקף 2 מתוך 3" in tip[1] and tip[2], tip)
            pg.mouse.click(*spot(half + 6))
            pg.mouse.click(*spot(4))
            check("...a press on the star plays from 8 seconds before it, a press elsewhere from there", pg.evaluate("went[0]") == half - 2 and abs(pg.evaluate("went[1]") - 4) <= 1, pg.evaluate("went"))
            pg.mouse.move(5, 5)
            pg.focus("#bar")
            pg.keyboard.press("Home")
            seen = []
            for k in ("ArrowRight", "ArrowRight", "ArrowRight", "ArrowRight", "ArrowRight", "ArrowLeft"):
                pg.keyboard.press(k)
                seen.append(pg.get_attribute("#bar", "aria-valuetext").split(", ")[1])
            check("...keyboard: the right arrow goes on in time (slide, slide, star, slide, stays), the left arrow back",
                  seen == ["שקף 1 מתוך 3", "שקף 2 מתוך 3", "★ רגע שסימנת", "שקף 3 מתוך 3", "שקף 3 מתוך 3", "★ רגע שסימנת"], seen)
            pg.keyboard.press("Enter")
            pg.keyboard.press("ArrowLeft")
            pg.keyboard.press("Escape")
            check("...Enter plays from there, Escape hides the card, and the page's own 5-second arrows stay out of it",
                  pg.evaluate("[went.length, went[2], document.querySelector('#barTip').hidden]") == [3, half - 2, True], pg.evaluate("went"))
            # the times under the axis never touch (24.12.2026: the last two lay one on the other in a narrow window)
            sizes = {}
            for w, zoom in ((1280, 1), (720, 1), (390, 1), (390, 1.5), (320, 1.5), (1280, 1)):
                pg.set_viewport_size({"width": w, "height": 800})
                pg.evaluate("z => { document.documentElement.style.zoom = z; }", zoom)
                pg.wait_for_timeout(250)
                r = pg.evaluate("[...document.querySelectorAll('#barScale span')].map(x => { const b = x.getBoundingClientRect(); return [b.left, b.right, x.textContent]; })")
                sizes[(w, zoom)] = (len(r), min(b[0] - a[1] for a, b in zip(r, r[1:])), r[0][2])
            check("the times under the axis never touch, by width and with large text, and all six are there on a wide window",
                  all(gap >= 8 and n >= 2 and first == "00:00:00" for n, gap, first in sizes.values()) and sizes[(1280, 1)][0] == 6, sizes)
            check("...no script errors", errs == [], errs)
            b.close()

# ------------------------------------------------- leaving the player closes the recording (10.12.2026: it stayed "open in the player")
L.LEAVE_GRACE_S = 1.0
s3 = app.start("rec", "he", L.run_recording, wav, "he", C, title="שיעור בבדיקה", course=C)
check("leaving: the recording opens again", wait(lambda: app.rec is not None and s3.ready, 20), s3.error)
rec3 = app.rec
post("/api/place", {"pos": 30.0, "paused": False})
post("/api/place", {"closed": True, "pos": 30.0, "paused": True})
post("/api/place", {"pos": 30.0, "paused": True})   # (a reload: the page is back within a moment)
time.sleep(2.0)
check("a reload of the player does not close the recording", not s3.done and not s3.detached, (s3.done, s3.detached))
post("/api/place", {"closed": True, "pos": 31.0, "paused": True})   # home
check("the player is left: the recording closes by itself", wait(lambda: s3.done, 10), s3.done)
st3 = json.loads(get("/api/app")[2])
check("...nothing is open any more (home does not go back to the player)", not st3.get("rec_open"), st3.get("rec_open"))
with open(rec3.cache_path, encoding="utf-8") as f:
    kept3 = json.load(f).get("pos")
check("...and its place is kept", kept3 == 31.0, kept3)

# a recording that still transcribes when the player is left: it goes on in the background, and closes when it is done
wav2 = os.path.join(vids, "שיעור ברקע.wav")
with wave.open(wav2, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(clip.tobytes())
model.delay = 1.0
s4 = app.start("rec", "he", L.run_recording, wav2, "he", C, title="שיעור ברקע", course=C)
check("background: the recording opens", wait(lambda: app.rec is not None and app.rec.stem == "שיעור ברקע" and s4.ready, 20), s4.error)
rec4 = app.rec
post("/api/place", {"pos": 0.0, "paused": False})
post("/api/place", {"closed": True, "pos": 0.0, "paused": True})
check("...left while it transcribes: it goes on in the background", wait(lambda: s4.detached, 10) and not s4.done, (s4.detached, s4.done))
st4 = json.loads(get("/api/app")[2])
check("...home is told (detached, how far) and is not sent back to the player", st4["session"]["detached"] and not st4.get("rec_open")
      and 0 <= st4["session"]["bg_pct"] < 100, (st4["session"].get("detached"), st4.get("rec_open"), st4["session"].get("bg_pct")))
check("...a ★ does not go to a recording nobody watches", not app.mark_moment("חשוב").get("ok"))
model.delay = 0.0
check("...it closes by itself when the transcript is done", wait(lambda: s4.done, 60) and rec4.complete(), (s4.done, rec4.progress()))

# a player that never reports (it did not load, or its window was killed with no pagehide): the recording closes as if it was left
# (10.12.2026: it stayed open for good, and home had no way back to it)
L.PLAYER_SILENT_S = 2.0
s5 = app.start("rec", "he", L.run_recording, wav, "he", C, title="שיעור בבדיקה", course=C)
check("silent player: the recording opens", wait(lambda: app.rec is not None and s5.ready, 20), s5.error)
check("...the player never reports: the recording closes by itself", wait(lambda: s5.done, 15), (s5.done, s5.detached))
s6 = app.start("rec", "he", L.run_recording, wav, "he", C, title="שיעור בבדיקה", course=C)
check("...a player that keeps reporting keeps it open", wait(lambda: app.rec is not None and s6.ready, 20), s6.error)
for _ in range(8):
    post("/api/place", {"pos": 40.0, "paused": True})
    time.sleep(0.5)
check("...(4 s of reports, past the silent limit: still open)", not s6.done, s6.done)
app.stop_session()
wait(lambda: s6.done, 15)

# ------------------------------------------------------- a recording half transcribed, whose progress file another program holds (an antivirus, OneDrive)
# (26.12.2026: a file that could not be read was taken for "no progress": everything was transcribed again, over what was there)
OLD = "משפט מהפעם הקודמת"


def half_done(name):
    """A recording with its first block transcribed and the place at 5 s, as the last run left it. -> (the file, its Recording)."""
    f = os.path.join(vids, name + ".wav")
    shutil.copyfile(wav, f)
    r = L.Recording(L.Media(f, title=name), DURATION, C)
    r.blocks, r.done, r.says, r.pos, r.changed = L.make_blocks(len(clip), 12), {0}, {0: [(1.0, OLD)]}, 5.0, True
    r.save(force=True)
    return f, r


def reopen(f, r, tries):
    """Open it again while its progress cannot be read for the first `tries` tries, let it finish, stop. -> (the Recording, its lines)."""
    left = [tries]

    def held_open(path, mode="r", *a, **k):
        if "r" in mode and str(path) == r.cache_path and left[0] > 0:
            left[0] -= 1
            raise PermissionError(13, "held")
        return builtins.open(path, mode, *a, **k)

    L.open = held_open
    try:
        ses = app.start("rec", "he", L.run_recording, f, "he", C, title=r.stem, course=C)
        wait(lambda: app.rec is not None and ses.ready, 20)
        got = app.rec
        wait(lambda: got.complete() and got.phase == "done", 60)
        app.stop_session()
        wait(lambda: ses.done, 15)
    finally:
        del L.open
    return got, [v for _, k, v in got.items() if k == "say"]


f, r = half_done("תפוסה לרגע")
got, said = reopen(f, r, 2)
check("the progress is held for a moment: the recording goes on from it", OLD in said and got.resume_at == 5.0, (said, got.resume_at))
f, r = half_done("תפוסה עד שהמודל נטען")
got, said = reopen(f, r, 5)
check("...held until the model is loaded: goes on from it too", OLD in said and got.resume_at == 5.0, (said, got.resume_at))
f, r = half_done("תפוסה כל הזמן")
got, said = reopen(f, r, 999)
kept_old = []
for n in os.listdir(r.dir):
    if os.path.isfile(os.path.join(r.dir, n)):
        with open(os.path.join(r.dir, n), encoding="utf-8") as fh:
            kept_old.append((n, OLD in fh.read()))
check("...never readable: transcribed again, and what was there is put aside, not written over", got.complete() and L.transcript_done(r.out_path)
      and any(x for _, x in kept_old), kept_old)

# a finished transcript whose progress file is held: the transcript is read, and stays where it is
with open(r.out_path, encoding="utf-8") as fh:
    finished = fh.read()
r3 = L.Recording(r.media, DURATION, C)


def no_state(path, mode="r", *a, **k):
    if "r" in mode and str(path) == r.cache_path:
        raise PermissionError(13, "held")
    return builtins.open(path, mode, *a, **k)


L.open = no_state
try:
    how = r3.restore()
finally:
    del L.open
r3.set_place({"pos": 20.0, "paused": True})
r3.save(force=True)
with open(r.out_path, encoding="utf-8") as fh:
    check("a finished transcript with its progress held: it stays as it was", how == "done" and fh.read() == finished, how)

# ...and when both are held until the model is loaded: the player, open since before, is told that there are lines now
real_restore, restores = L.Recording.restore, []


def no_files(path, mode="r", *a, **k):
    if "r" in mode and str(path) in (r.cache_path, r.out_path):
        raise PermissionError(13, "held")
    return builtins.open(path, mode, *a, **k)


def restore_late(self):
    if not restores:
        L.open = no_files   # (only while it is read for the first time)
    try:
        restores.append(real_restore(self))
    finally:
        if len(restores) == 1:
            del L.open
    return restores[-1]


L.Recording.restore = restore_late
try:
    s8 = app.start("rec", "he", L.run_recording, r.media.path, "he", C, title=r.stem, course=C)
    wait(lambda: app.rec is not None and s8.ready, 20)
    rec8 = app.rec
    seen_rev = rec8.state(-1)["rev"]
    wait(lambda: rec8.complete() and rec8.phase == "done", 60)
    late = rec8.state(seen_rev).get("lines")
    app.stop_session()
    wait(lambda: s8.done, 15)
finally:
    L.Recording.restore = real_restore
check("a finished recording read only at the second try: the player gets its lines", restores == [None, "done"] and bool(late), (restores, late))

# what could not be read cannot be put aside either: it is not written over
f, r = half_done("תפוסה גם להעברה")
r2 = L.Recording(r.media, DURATION, C)
real_replace = L.os.replace


def no_replace(src, dst):
    if os.path.dirname(str(src)) == r.dir and not str(src).endswith(".tmp"):
        raise PermissionError(13, "held")
    return real_replace(src, dst)


def no_read(path, mode="r", *a, **k):
    if "r" in mode and str(path) == r.cache_path:
        raise PermissionError(13, "held")
    return builtins.open(path, mode, *a, **k)


L.open = no_read
try:
    r2.restore()
finally:
    del L.open
r2.blocks, r2.done, r2.says, r2.changed = r.blocks, {1}, {1: [(13.0, "חדש")]}, True
L.os.replace = no_replace
try:
    r2.save(force=True)
finally:
    L.os.replace = real_replace
with open(r.cache_path, encoding="utf-8") as fh:
    check("...held for writing too: nothing is written over it", OLD in fh.read())
r2.save(force=True)
with open(r.cache_path, encoding="utf-8") as fh:
    check("...and the new text is saved once the file is let go", "חדש" in fh.read())

# the last save, when the recording is closed: a file that is held for a moment is tried again (26.12.2026: it was lost, with no word in the log)
f, r = half_done("שמירה אחרונה")
logged, real_log, left = [], L.append_error_log, [0]


def busy_replace(src, dst):
    if str(dst) == r.cache_path and left[0] > 0:
        left[0] -= 1
        raise PermissionError(13, "held")
    return real_replace(src, dst)


L.os.replace, L.append_error_log = busy_replace, logged.append
try:
    s7 = app.start("rec", "he", L.run_recording, f, "he", C, title=r.stem, course=C)
    wait(lambda: app.rec is not None and s7.ready, 20)
    rec7 = app.rec
    wait(lambda: rec7.complete() and rec7.phase == "done", 60)
    time.sleep(1)
    rec7.set_place({"pos": 33.0, "paused": True})
    left[0] = 4
    app.stop_session()
    wait(lambda: s7.done, 15)
finally:
    L.os.replace, L.append_error_log = real_replace, real_log
with open(r.cache_path, encoding="utf-8") as fh:
    last = json.load(fh)
check("the last save is tried again: the place and the text are kept", last["pos"] == 33.0 and len(last["done"]) == len(last["blocks"]), (last["pos"], last["done"]))
check("...the failure is in the error log once, without the transcript", len(logged) == 1 and "PermissionError" in logged[0] and OLD not in logged[0], logged)

# a YouTube lecture: which parts are done and where you stopped are kept again and again while it plays, not only the first time
# (26.12.2026: the file is hidden, and Windows does not open a hidden file for writing, so every save after the first one failed in silence)
yt_dir = os.path.join(L.LIB_DIR, C, "סרטון")
os.makedirs(yt_dir)
for sec in (30, 60, 900):
    L.save_yt_state(yt_dir, L.Coverage([[0, sec]]), sec, L.Coverage([[0, sec + 5]]))
_, _, y_cov, y_pos, _, y_seen, _ = L.read_yt_lecture(yt_dir)
check("YouTube: the place kept last is the one the video goes on from", y_pos == 900, y_pos)
check("...with the parts already transcribed and the parts already looked at", y_cov.spans == [(0.0, 900.0)] and y_seen.spans == [(0.0, 905.0)],
      (y_cov.spans, y_seen.spans))
if os.name == "nt":
    import ctypes
    check("...and the file stays hidden", ctypes.windll.kernel32.GetFileAttributesW(os.path.join(yt_dir, L.YT_STATE)) & 0x2)

# a save that fails (another program holds the file): what was kept before stays whole, nothing is left behind, and the log says so
logged = []


def held(*a):
    raise PermissionError(13, "held")


L.os.replace, L.append_error_log = held, logged.append
try:
    L.save_yt_state(yt_dir, L.Coverage([[0, 1000]]), 1000)
finally:
    L.os.replace, L.append_error_log = real_replace, real_log
check("YouTube: a save that fails leaves the place kept before", L.read_yt_lecture(yt_dir)[3] == 900, L.read_yt_lecture(yt_dir)[3])
check("...and no half-written file", os.listdir(yt_dir) == [L.YT_STATE], os.listdir(yt_dir))
check("...and it is written in the error log", len(logged) == 1 and "PermissionError" in logged[0], logged)

# a library copied back from a backup can come with read-only files
os.chmod(os.path.join(yt_dir, L.YT_STATE), 0o444)
L.save_yt_state(yt_dir, L.Coverage([[0, 1200]]), 1200)
check("YouTube: the place is kept over a read-only file too", L.read_yt_lecture(yt_dir)[3] == 1200, L.read_yt_lecture(yt_dir)[3])


# a video watched to its end starts from the beginning the next time, not at its last second (the same 10 seconds as the player of recordings)
def place_at(pos, duration):
    ck = L.YtClock()
    ck.set({"pos": pos, "playing": False, "duration": duration})
    return L.yt_place(ck)


check("YouTube: a video left in the middle goes on from there", place_at(900, 2400) == 900, place_at(900, 2400))
check("...one left at its end starts over", (place_at(2400, 2400), place_at(2392, 2400)) == (0.0, 0.0), (place_at(2400, 2400), place_at(2392, 2400)))
check("...and a length that is not known changes nothing", place_at(900, 0) == 900, place_at(900, 0))

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.stdout.flush()
os._exit(1 if fails else 0)
