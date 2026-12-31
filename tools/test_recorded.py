"""The transcript of a recording, piece by piece (hevanti_recording.py): how it is cut, which part comes next, its file and the progress beside it (also
damaged, or held by another program), the same recording opened again and another one with its name, what the player and the AI are told (also through
the real connector, hevanti_mcp.py). No sound, model or browser; all of it together: test_recording. In temporary folders, any OS:
  python3 tools/test_recorded.py"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.realpath(tempfile.mkdtemp())
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), BZM_NO_BROWSER="1")
for x in ("data", "local"):
    os.makedirs(os.path.join(TMP, x))
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
import hevanti_mcp as M  # noqa: E402
_parts.whole(L)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:600]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


class Clock:
    """The computer's clock, moved by the test."""
    now = 1_800_000_000.0

    def time(self):
        return self.now

    def __getattr__(self, name):
        return getattr(time, name)


clock, logged, slept = Clock(), [], []
L.time, L.save_error = clock, logged.append
C, SR = "פיזיקה", L.TARGET_SR
L.set_language("he")


def media(title="תנועה", video=True):
    m = L.Media(os.path.join(TMP, title + ".mp4"))
    m.title = title
    m.video = m.path if video else None
    return m


def recording(title="תנועה", duration=100, course=C, blocks=((0, 30), (30, 60), (60, 100)), video=True):
    r = L.Recording(media(title, video), duration, course)
    r.blocks = [tuple(float(x) for x in b) for b in blocks]
    return r


# ---------------------------------------------------------------- 1. how it is cut
sizes = {sec: L.make_blocks(int(sec * SR), 90) for sec in (0, 1, 90, 116, 118, 300)}
check("cut into blocks of about the size, with no tiny one at the end, and none for no sound", [len(b) for b in sizes.values()] == [0, 1, 1, 1, 2, 4], {k: len(b) for k, b in sizes.items()})
check("...one after the other, to the end", all(b[0][0] == 0 and b[-1][1] == s and all(x[1] == y[0] for x, y in zip(b, b[1:])) for s, b in sizes.items() if s), sizes[300])
sound = L.np.full(30 * SR, 0.2, dtype=L.np.float32)
sound[int(8.5 * SR):9 * SR] = 0
got = L.make_blocks(len(sound), 10, sound)
check("...in a quiet moment", 8.5 <= got[0][1] <= 9 and got[-1][1] == 30, got)

# ---------------------------------------------------------------- 2. a transcript that is there
HEAD = "# תמלול הקלטה (עברית) - {} | אורך: {} | גרסה: 2.34 | מודל: x\n"
p = write(os.path.join(TMP, "a.txt"), HEAD.format("תנועה", "1:02:03") + "[00:00:05] אחת\nלא שורה\n[00:00:09] (עוד לא תומלל עד 00:00:20)\n[01:00:00] [צילום מסך: שקופיות/01-00-00.jpg]\n[01:00:02] שתיים\n")
says, shots = L.read_transcript(p)
check("read back: the lines and the slides, without the notes of missing parts", says == [(5.0, "אחת"), (3602.0, "שתיים")] and shots == {"01-00-00.jpg": 3600.0}, (says, shots))
check("its length is in its first line; it is not done before its end mark", L.transcript_length(p) == 3723 and L.transcript_done(p) is False)
write(p, "שורה\n# סוף - 0 צילומי מסך\n")
check("...done with it; a file of something else has no length", L.transcript_done(p) is True and L.transcript_length(p) is None)
nowhere = os.path.join(TMP, "אין.txt")
check("...and a file that is not there is neither, with no error", L.transcript_done(nowhere) is False and L.transcript_length(nowhere) is None and not logged, logged)

# ---------------------------------------------------------------- 3. the same recording again, and another one with its name


def there(course, name, length):
    write(L.lecture_txt(L.lecture_dir(course, name)), HEAD.format(name, length) if length else "משהו אחר\n")


there("ביולוגיה", "שיעור [1]", "0:10:00")
there(C, "אחר", "0:10:00")
check("opened before: found in the course it is in now, by its name and length (2 seconds apart is the same)", L.find_recording("שיעור [1]", 601.9) == ("ביולוגיה", "שיעור [1]"), L.find_recording("שיעור [1]", 601.9))
check("...another length, another name or a length that is not known: not it", [L.find_recording("שיעור [1]", 604), L.find_recording("שיעור 1", 600), L.find_recording("שיעור [1]", 0)] == [None] * 3)
there("ביולוגיה", "שיעור [1] (2)", "0:20:00")
there(C, "קצר", "0:00:01")
check("...also one that got '(2)'; and a length that is not known is not a short one", (L.find_recording("שיעור [1]", 1200), L.find_recording("קצר", 0)) == (("ביולוגיה", "שיעור [1] (2)"), None), L.find_recording("שיעור [1]", 1200))
check("the same one: its folder, in whatever course", L.free_stem(C, "שיעור [1]", 600) == ("ביולוגיה", "שיעור [1]"))
check("a new one: a folder of its name in its course", L.free_stem(C, "חדש", 600) == (C, "חדש"))
there(C, "שיעור", "0:10:00")
check("another recording with the same name: '(2)'", L.free_stem(C, "שיעור", 900) == (C, "שיעור (2)"), L.free_stem(C, "שיעור", 900))
there(C, "שיעור (2)", "0:15:00")
check("...found again under it, and a third gets '(3)'", L.free_stem("ביולוגיה", "שיעור", 900) == (C, "שיעור (2)") and L.free_stem(C, "שיעור", 1200) == (C, "שיעור (3)"), L.free_stem(C, "שיעור", 1200))
there(C, "לא שלי", "")
check("a folder with something else in it is not taken", L.free_stem(C, "לא שלי", 600) == (C, "לא שלי (2)"))
check("a name Windows does not take, and no course: a folder that works", (lambda r: r.course == L.NO_COURSE and r.stem == "א ב" and r.rel_transcript == f"{L.NO_COURSE}/א ב/א ב.txt")(L.Recording(media("א?ב"), 60)))

# ---------------------------------------------------------------- 4. which part comes next
r = recording("סדר", 3000, blocks=[(i * 300, i * 300 + 300) for i in range(10)])
check("nobody watches: from the beginning, each part once", [r.claim_block(), r.claim_block()] == [0, 1] and r.busy == {0, 1})
r.set_place({"pos": 1520, "paused": False})
check("watching: that part, then the ones after it", [r.claim_block() for _ in range(3)] == [5, 6, 7], r.busy)
check("...but not more than 10 minutes ahead: then what is missing from the beginning", r.claim_block() == 2, r.busy)
r.release_block(5)
clock.now += 61
check("no word from the player for a minute: in order again", [r.claim_block(), r.claim_block(), r.claim_block()] == [3, 4, 5], r.busy)
r.set_place({"pos": 603, "paused": False})
r.release_block(0)
r.release_block(1)
check("a moment after the beginning of a part: the one before it still counts (5 seconds)", [r.claim_block(), r.claim_block()] == [1, 0], r.busy)
check("nothing left: nothing", [r.claim_block() for _ in range(3)] == [8, 9, None])
r.add_say(2, 610, "זמני")
r.clear_block(2)
r.add_say(2, 605, "ראשון")
r.add_say(2, 700, "שני")
before = r.text_before(3)
r.block_done(2)
check("a part's text goes on to the next only once it is done; a part that begins again loses its half-done lines", before == "" and r.text_before(3) == "ראשון שני" and r.text_before(0) == "", (before, r.text_before(3)))

# ---------------------------------------------------------------- 5. its file
r = recording()
empty = (r.__class__(media("ריק"), 60, C))
check("before it is cut: nothing is ready, nothing is saved", (empty.complete(), empty.progress(), empty.ready_ranges(), empty.items()) == (False, 0, [], []) and not (empty.save(force=True) or os.path.exists(empty.dir)))
r.model_desc = "turbo"
r.add_say(1, 31.4, "באמצע")
r.block_done(1)
text = r.transcript_text().splitlines()
check("half done: the first line, how much is ready, and a note for each missing part",
      text == [f"# תמלול הקלטה (עברית) - תנועה | אורך: 00:01:40 | גרסה: {L.VERSION} | מודל: turbo", '# בעבודה: 30% מוכן. חלקים שעוד לא תומללו מסומנים "(עוד לא תומלל)".',
               "[00:00:00] (עוד לא תומלל עד 00:00:30)", "[00:00:31] באמצע", "[00:01:00] (עוד לא תומלל עד 00:01:40)"], text)
check("...and it is in the file, with the progress beside it", read(r.out_path).splitlines() == text and json.loads(L.read_held(r.cache_path))["done"] == [1])
check("...the ready parts for the player's bar", r.ready_ranges() == [[30.0, 60.0]] and r.progress() == 30, r.ready_ranges())
gap = recording("רווח")
check("missing parts that touch are one note", gap.items() == [(0.0, "gap", 100.0)], gap.items())
gap.busy, gap.says[0] = {0}, [(2.0, "בתמלול")]
check("...a part that is being transcribed shows its lines, and the note after them", gap.items() == [(2.0, "say", "בתמלול"), (2.01, "gap", 100.0)], gap.items())
r.add_shot(31.4, "00-00-31.jpg")
r.block_done(0)
r.add_say(2, 61, "סוף")
r.block_done(2)
check("all the text and not all the slides: no end mark", r.complete() and not r.finished() and not L.transcript_done(r.out_path) and "בעבודה" not in read(r.out_path))
r.set_slides_done()
text = read(r.out_path).splitlines()
check("done: the slides in their places (after what was said in that second), and the end", text[1:] == ["[00:00:31] באמצע", f"[00:00:31] [צילום מסך: {L.SLIDES_NAME}/00-00-31.jpg]", "[00:01:01] סוף", "# סוף - 1 צילומי מסך"], text)
check("...the whole bar is one stretch", r.ready_ranges() == [[0.0, 100.0]] and r.progress() == 100, r.ready_ranges())
L.set_language("en")
en = r.transcript_text().splitlines()[0]
L.set_language("he")
check("a recording in English says so", "(אנגלית)" in en, en)

# when it is written, and a file that another program holds
r = recording("שמירה")
r.add_say(0, 1, "אחת")
r.save()
first = os.path.exists(r.out_path)
r.add_say(0, 2, "שתיים")
r.save()
soon = read(r.out_path)
clock.now += 2
r.save()
check("saved at most every 2 seconds, and nothing is forgotten", first and "שתיים" not in soon and r.changed is False and r.items()[1][2] == "שתיים" and "שתיים" in read(r.out_path), (first, soon))
stamp = os.stat(r.out_path).st_mtime_ns
r.save(force=True)
check("...nothing new: not written again", os.stat(r.out_path).st_mtime_ns == stamp)
real_replace, real_sleep, block = os.replace, time.sleep, []


def held(a, b):
    if any(str(b).endswith(x) for x in block):
        raise PermissionError(13, "held")
    return real_replace(a, b)


Clock.sleep = lambda self, s: slept.append(s)
os.replace = held
try:
    old, block[:] = read(r.out_path), [".txt"]
    r.add_say(0, 3, "שלוש")
    r.save(force=True, tries=3)
    stays, marked, tried = read(r.out_path) == old, r.changed, len(slept)
    r.save(force=True)
    said = list(logged)
    block[:] = []
    r.save(force=True)
    check("the transcript is held: it stays whole as it was, tried again (0.4 seconds apart), and once in the error log", stays and marked and tried == 2 and set(slept) == {0.4} and said == ["save recording"], (stays, marked, slept, said))
    check("...and written once it is let go", "שלוש" in read(r.out_path) and not r.changed and not r.save_failed)
    logged.clear()
    block[:] = [L.STATE_NAME]
    r.set_place({"pos": 50, "paused": True})
    r.save(force=True)
    was = r.place_changed, r.saved_pos
    block[:] = []
    r.save(force=True)
    check("the progress is held: the place is written the next time", was == (True, None) and (r.place_changed, r.saved_pos) == (False, 50.0) and logged == ["save recording"], (was, r.saved_pos, logged))
finally:
    os.replace = real_replace
logged.clear()

# ---------------------------------------------------------------- 6. opened again
r = recording("המשך")
r.model_desc = "turbo"
r.add_say(0, 1.5, "ראשון")
r.block_done(0)
r.add_shot(12, "00-00-12.jpg")
r.set_place({"pos": 42.5, "closed": True})
r2 = L.Recording(media("המשך"), 100.6, C)
check("in the middle: goes on with what was ready, from the place", r2.restore() == "resumed" and r2.blocks == r.blocks and r2.done == {0} and r2.says == {0: [(1.5, "ראשון")]} and r2.shots == {"00-00-12.jpg": 12.0}
      and r2.resume_at == 42.5 and r2.model_desc == "turbo" and not r2.unread, (r2.blocks, r2.done, r2.says, r2.shots, r2.resume_at))
state = json.loads(L.read_held(r.cache_path))


def again(text, duration=100):
    if os.path.exists(r.cache_path):
        os.remove(r.cache_path)
    if text is not None:
        write(r.cache_path, text if isinstance(text, str) else json.dumps(text))
    x = L.Recording(media("המשך"), duration, C)
    return x.restore(), x


got = {k: again(v)[0] for k, v in (("another language", dict(state, lang="en")), ("another length", dict(state, duration=102)), ("not cut yet", dict(state, blocks=[])), ("damaged", '{"v": 2, "bl'),
                                   ("something else", "[1]"), ("empty", ""), ("not there", None))}
check("progress that does not fit, is damaged or is not there: from the beginning, with no error", set(got.values()) == {None} and not logged, (got, logged))
how, x = again(state, 0)
check("a file that does not say how long it is: the length from before", how == "resumed" and x.duration == 100.0, (how, x.duration))
r.block_done(1)
r.block_done(2)
r.set_slides_done()
how, x = again(None)
check("finished, and the progress was deleted: the text is read from the transcript, whole", how == "done" and x.complete() and x.finished() and x.says == {0: [(1.0, "ראשון")]} and x.shots == {"00-00-12.jpg": 12.0} and x.phase == "done"
      and x.resume_at is None, (how, x.says, x.shots))
how, x = again({"pos": 7})
check("...with the progress: from the place", how == "done" and x.resume_at == 7.0, (how, x.resume_at))
r = recording("בצד")
r.add_say(0, 1, "ישן")
r.block_done(0)
x = L.Recording(media("בצד"), 100, C)
x.blocks, x.unread = [(0.0, 100.0)], True
x.add_say(0, 1, "חדש")
x.save(force=True)
aside = {n: L.read_held(os.path.join(x.dir, n)) for n in os.listdir(x.dir) if ".old-" in n}
check("what could not be read is put aside, both files, before the new ones are written", len(aside) == 2 and all("ישן" in t for t in aside.values()) and "חדש" in read(x.out_path) and "ישן" not in read(x.out_path) and not x.unread, aside)

# ---------------------------------------------------------------- 7. what the player is told, and what it tells
r = recording("נגן")
r.add_say(0, 1.234, "שלום")
r.block_done(0)
r.add_shot(20.5, "00-00-20.jpg")
write(os.path.join(r.dir, L.MARKS_NAME), json.dumps({"marks": [{"t": 9.5, "kind": "חשוב"}, "x", {"t": "y"}]}))
st = r.state(-1)
check("the player gets the lines, the slides, the missing parts and the marks", st["lines"] == [{"t": 1.23, "x": "שלום"}, {"t": 20.5, "img": "00-00-20.jpg"}, {"t": 30.0, "gap": 100.0}] and st["marks"] == [{"t": 9.5, "kind": "חשוב"}], st)
check("...what it is and how far", (st["title"], st["duration"], st["lang"], st["ready"], st["progress"], st["complete"], st["slides_done"], st["has_video"], st["plays_video"], st["transcript"])
      == ("נגן", 100.0, "he", [[0.0, 30.0]], 30, False, False, True, True, f"{C}/נגן/נגן.txt"), st)
check("...the lines only when something changed", "lines" not in r.state(st["rev"]) and "lines" in r.state(st["rev"] - 1))
r.save(force=True)
for d in ({"pos": "x"}, {"pos": None}, {}, {"pos": []}):
    r.set_place(d)
check("a report with nonsense in it changes nothing", r.pos is None and not r.place_changed, r.pos)
r.set_place({"pos": -3, "paused": False})
r.save(force=True)
r.set_place({"pos": 4.9, "paused": False})
near = r.place_changed
r.set_place({"pos": 5, "paused": False})
check("the place: never before the beginning; kept again when it moved 5 seconds", r.saved_pos == 0.0 and not near and r.place_changed and r.playing, (r.saved_pos, near))
r.set_place({"pos": 6, "ended": True, "paused": False, "error": "ש" * 500})
check("the end of the recording is not playing; an error of the browser is kept, short", not r.playing and len(r.media_error) == 200)
r.set_place({"pos": 7.5, "closed": True})
check("left: the exact place is written at once", json.loads(L.read_held(r.cache_path))["pos"] == 7.5 and r.resume_at == 7.5 and r.left_at == clock.now and not r.page_alive(), (r.resume_at, r.left_at))
r.set_place({"pos": 8})
check("...and open again: not left", r.left_at is None and r.page_alive())

# ---------------------------------------------------------------- 8. what the AI is told
r = recording("AI", 4000, blocks=((0, 600), (600, 1200), (1200, 4000)))
for t, x in ((100, "ישנה"), (330, "לפני ארבע דקות"), (560, "עכשיו"), (590, "עוד מעט"), (599, "אחר כך")):
    r.add_say(0, t, x)
r.block_done(0)
r.add_shot(300, "00-05-00.jpg")
r.add_shot(580, "00-09-40.jpg")
t = r.now_text("http://x/player")
check("not watched yet: said, with where the player is", t.splitlines()[0] == "מצב: צפייה בהקלטה (עברית)" and "\nהקלטה: AI (אורך 01:06:40)\n" in t and "אתה כאן: עוד לא התחלת לצפות. הנגן: http://x/player" in t and "מה נאמר" not in t, t)
r.set_place({"pos": 565, "paused": False})
t = r.now_text("u")
check("the place, how much is ready, the slide of that place", "\nאתה כאן: 00:09:25 מתוך 01:06:40 (מתנגן)\n" in t and f"\nתמלול מלא: {C}/AI/AI.txt (עדיין בעבודה: 15% מוכן)\n" in t
      and f"השקופית שעל המסך עכשיו: {C}/AI/{L.SLIDES_NAME}/00-05-00.jpg (מ-00:05:00)" in t, t)
mid, after = t.split("שלפני המקום שלך:\n")[1].split("\n\nממש אחרי המקום שלך (עוד לא שמעת):\n")
check("the 4 minutes before the place, and the 30 seconds after it", mid.splitlines() == ["[00:05:30] לפני ארבע דקות", "[00:09:20] עכשיו"]
      and after.splitlines() == [f"[00:09:40] [צילום מסך: {C}/AI/{L.SLIDES_NAME}/00-09-40.jpg]", "[00:09:50] עוד מעט"], (mid, after))
r.set_place({"pos": 1000, "paused": True, "error": "x"})
t = r.now_text("u")
check("a part that is not ready: said, from where these minutes begin", "[00:12:40] (החלק הזה עוד בתמלול - יהיה מוכן בקרוב)" in t and "(בהשהיה)" in t and "הדפדפן לא מצליח לנגן" in t, t)
clock.now += 76
t = r.now_text("http://x/player")
check("the player is closed: the last place, and how to open it", "00:16:40 מתוך 01:06:40 - הנגן סגור, זה המקום האחרון. לפתוח שוב: http://x/player" in t, t)
L.set_language("en")
t = r.now_text("u")
L.set_language("he")
check("a recording in English says so to the AI too", t.splitlines()[0].endswith("(אנגלית)"), t[:60])
server = [v for v in vars(M).values() if isinstance(v, type) and hasattr(v, "now_status")][0]
library = [v for v in vars(M).values() if isinstance(v, type) and hasattr(v, "now_text")][0]
s = server.__new__(server)
s.lib = library.__new__(library)
s.lib.root = L.LIB_DIR
r.set_place({"pos": 565, "paused": False})
L.write_now_file(r.now_text("u"))
body = s.lib.now_text()
check("the connector reads a recording, its transcript and slide", "צופה עכשיו בהקלטה או בסרטון" in s.now_status(body) and M.NOW_SLIDE.search(body).group(1) == f"{C}/AI/{L.SLIDES_NAME}/00-05-00.jpg"
      and M.NOW_TRANSCRIPT.search(body).group(1) == f"{C}/AI/AI.txt", (s.now_status(body), body))
check("a file like this one left by a crash is known at the next start", body.startswith(L.NOW_RUNNING))
check("nothing went wrong on the way", not logged, logged)

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
