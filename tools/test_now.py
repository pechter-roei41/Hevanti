"""now_watching.txt during a live lecture (hevanti_now.py): what the AI is told about this moment - the last minutes, the draft, the newest picture, the
language and the course -, that the file is written whole and again after another program held it, how often, and that it does not go on saying that a
lecture runs. The file is also read by the real connector (hevanti_mcp.py). In temporary folders, any OS:
  python3 tools/test_now.py"""
import datetime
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
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def clock(t):
    return datetime.datetime.fromtimestamp(t).strftime("%H:%M:%S")


C, REL = "פיזיקה", "פיזיקה/הרצאה 1/הרצאה 1.txt"
START = datetime.datetime(2026, 12, 31, 9, 5)
COPY = os.path.join(L.LIB_DIR, C, L.COURSE_NOW_NAME)


def live(**k):
    return L.LiveNow(REL, START, course=k.pop("course", C), **k)


# ---------------------------------------------------------------- 1. the file is written whole, or stays as it was
check("the file is in the library, where the connector looks for it", L.NOW_FILE == os.path.join(L.LIB_DIR, M.NOW_NAME), L.NOW_FILE)
os.rmdir(L.LIB_DIR) if os.path.isdir(L.LIB_DIR) else None
check("written, with the folder when it is not there yet", L.write_now_file("שלום\n\n") is True and read(L.NOW_FILE) == "שלום\n", read(L.NOW_FILE))
os.makedirs(os.path.dirname(COPY))
real_replace, real_error, logged = os.replace, L.save_error, []


def held(a, b):
    raise PermissionError(13, "held")


os.replace = held
try:
    told = L.write_now_file("חדש")
finally:
    os.replace = real_replace
check("a file that another program holds stays as it was, and the caller knows", told is False and read(L.NOW_FILE) == "שלום\n", (told, read(L.NOW_FILE)))
body = f"מצב: הרצאה חיה\nתמלול מלא: {REL}\n"
check("the course's folder gets a copy", L.write_now_file(body) is True and read(COPY) == body, read(COPY))
real_course, L.course_now_write = L.course_now_write, lambda text: 1 / 0
L.save_error = logged.append
try:
    told = L.write_now_file("בלי עותק")
finally:
    L.course_now_write, L.save_error = real_course, real_error
check("a copy that fails is in the error log, and does not count as a file that was not written", told is True and read(L.NOW_FILE) == "בלי עותק\n" and logged == ["course now"], (told, logged))

# ---------------------------------------------------------------- 2. what it says
now = time.time()
L.set_language("he")
n = live()
t = n.text()
check("a lecture that has just begun", t.startswith("מצב: הרצאה חיה - התמלול רץ עכשיו (עברית) | קורס: פיזיקה\nהתחילה ב-09:05 | עכשיו: ") and f"\nתמלול מלא: {REL}\n" in t
      and "צילום המסך האחרון: עוד אין" in t and t.endswith("מה נאמר ב-5 הדקות האחרונות:\n(עוד לא נאמר כלום)"), t)
L.set_language("en")
t = n.text()
L.set_language("he")
check("the language of the lecture is the one of this moment", "רץ עכשיו (אנגלית)" in t and "רץ עכשיו (עברית)" in n.text(), t[:80])
check("no course: it is not named", "קורס" not in live(course=L.NO_COURSE).text() and "קורס" not in live(course="").text())
n.add(now - 20, "שנייה")
n.add(now - 60, "ראשונה")
n.add_shot(now - 10, "פיזיקה/הרצאה 1/שקופיות/a.jpg")
t = n.text()
want = [f"[{clock(now - 60)}] ראשונה", f"[{clock(now - 20)}] שנייה", f"[{clock(now - 10)}] [צילום מסך: פיזיקה/הרצאה 1/שקופיות/a.jpg]"]
check("what was said, each line with its time, in the order of the times", t.split("האחרונות:\n")[1].splitlines() == want, t)
check("the newest picture, with its time", f"צילום המסך האחרון: פיזיקה/הרצאה 1/שקופיות/a.jpg (מ-{clock(now - 10)})" in t, t)
n.pending_s = 9.7
check("seconds that are still being transcribed are said", n.text().endswith("ממש עכשיו: מה שנאמר ב-9 השניות האחרונות עוד בתמלול."), n.text()[-120:])
n.set_draft("המשפט הזה")
check("...with a draft: the draft, and that it is not final", n.text().endswith("ממש עכשיו (טיוטה, עוד לא סופי): המשפט הזה"), n.text()[-120:])
n.set_draft("")
n.pending_s = 2.9
check("...and less than 3 seconds are not", "ממש עכשיו" not in n.text())
n.block_s, n.queue_len = 0.5, lambda: 20
check("sound that waits in the queue counts too", n.queued_s() == 10.0 and "ב-12 השניות" in n.text(), n.text()[-100:])
n.queue_len = lambda: 1 / 0
check("...and a queue that cannot be counted does not stop the file", n.queued_s() == 0.0 and n.text())

# the last 5 minutes only in the file; everything for the page
n = live()
n.add(now - 1000, "ישנה")
n.add(now - 290, "לפני כמעט חמש דקות")
n.add(now, "עכשיו")
check("the file has the last 5 minutes, the page has everything", "ישנה" not in n.text() and "כמעט חמש" in n.text() and [x for _, x in n.all] == ["ישנה", "לפני כמעט חמש דקות", "עכשיו"]
      and [x for _, x in n.lines] == ["לפני כמעט חמש דקות", "עכשיו"], (n.text(), n.all, n.lines))
n = live()
n.add(now - 301, "ישנה")
check("after a break the old lines are not called the last 5 minutes", n.text().endswith("(לא נאמר כלום בחמש הדקות האחרונות)"), n.text()[-80:])

# ---------------------------------------------------------------- 3. when it is written
n = live()
wrote, real_write = [], L.write_now_file
answers = []
L.write_now_file = lambda text: (wrote.append(text), answers.pop(0) if answers else True)[1]
try:
    n.write()
    n.write()
    check("nothing new: not written again", len(wrote) == 1, len(wrote))
    n.set_draft("א")
    n.write()
    n.set_draft("א")
    n.write()
    check("a new draft is written, the same one is not", len(wrote) == 2, len(wrote))
    n.add(now, "שורה")
    answers[:] = [False, True]
    n.write()
    n.write()
    n.write()
    check("a file that was held is written at the next time, once", len(wrote) == 4 and wrote[3].endswith("ממש עכשיו (טיוטה, עוד לא סופי): א") and "שורה" in wrote[2], len(wrote))
    # the thread: at most every EVERY_S while there is news, every BEAT_S when nobody speaks; a held file does not count as written
    check("it is written every 3 seconds at most, and every half a minute when nobody speaks", (L.LiveNow.EVERY_S, L.LiveNow.BEAT_S, L.LiveNow.KEEP_S) == (3, 30, 300))

    class Beat:
        """stop_evt with a clock of its own: each wait is EVERY_S seconds, `steps` of them."""
        def __init__(self, steps, news=lambda i: None):
            self.steps, self.news, self.i = steps, news, 0

        def wait(self, s):
            made_up.now += s
            self.i += 1
            self.news(self.i)
            return self.i > self.steps

    class Clock:
        now = 1_800_000_000.0

        def time(self):
            return self.now

        def __getattr__(self, name):
            return getattr(time, name)
    made_up, real_time = Clock(), L.time
    L.time = made_up
    try:
        def times(steps, news=lambda n, i: None, first=()):
            n = live()
            n.dirty = False
            n.stop_evt, at = Beat(steps, lambda i: news(n, i)), []
            begin, held_first = made_up.now, list(first)

            def put(text):
                at.append(round(made_up.now - begin))
                return held_first.pop(0) if held_first else True
            L.write_now_file = put
            n.run()
            return at
        got = times(30)
        check("nobody speaks for a minute and a half: still written, so the AI knows that the lecture runs", got == [30, 60, 90], got)
        got = times(5, lambda n, i: n.add(made_up.now, "עוד"))
        check("somebody speaks: every 3 seconds", got == [3, 6, 9, 12, 15], got)
        got = times(24, lambda n, i: n.add(made_up.now, "שורה") if i == 2 else None, first=[False, False, True])
        check("held: tried again every 3 seconds, and the half a minute counts from when it was written", got == [6, 9, 12, 42, 72], got)
    finally:
        L.time = real_time
finally:
    L.write_now_file = real_write

# ---------------------------------------------------------------- 4. the end, and what the connector understands
server = [v for v in vars(M).values() if isinstance(v, type) and hasattr(v, "now_status")][0]
library = [v for v in vars(M).values() if isinstance(v, type) and hasattr(v, "now_text")][0]
s = server.__new__(server)
s.lib = library.__new__(library)
s.lib.root = L.LIB_DIR
n = live()
n.add(now, "מומנט סביב A")
n.add_shot(now, "פיזיקה/הרצאה 1/שקופיות/a.jpg")
n.write()
text = s.lib.now_text()
check("the connector reads a live lecture, its course and its slide", "הרצאה חיה רצה עכשיו בקורס \"פיזיקה\"" in s.now_status(text) and M.NOW_SLIDE.search(text).group(1) == "פיזיקה/הרצאה 1/שקופיות/a.jpg"
      and M.NOW_TRANSCRIPT.search(text).group(1) == REL, (s.now_status(text), text))
check("a file like this one left by a crash is known at the next start", text.startswith(L.NOW_RUNNING))
n.start()
n.finish(REL)
n.join(10)
text = s.lib.now_text()
check("the lecture ended: the file, the course's copy and the connector say so", "אין כרגע הרצאה חיה" in s.now_status(text) and f"ההרצאה האחרונה: {REL} (הסתיימה ב-" in text and read(COPY) == text, (text, read(COPY)))
check("...and nothing writes the old text after that", not n.is_alive() and read(L.NOW_FILE) == text and not os.path.exists(L.NOW_FILE + ".tmp"))

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
