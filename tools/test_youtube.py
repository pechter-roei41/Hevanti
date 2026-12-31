"""A YouTube video in Hevanti's player, piece by piece (hevanti_youtube.py): which video a link means, the reports of the player and where to photograph
it, what the AI is told (also through the real connector, hevanti_mcp.py), and the lecture's files: found again, read, put in order. No YouTube, no
window is opened. The whole of it together: test_youtube_live, test_live_slides. In temporary folders, any OS:
  python3 tools/test_youtube.py"""
import datetime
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
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class Clock:
    """The computer's clock, moved by the test."""
    now = 1_800_000_000.0

    def time(self):
        return self.now

    def __getattr__(self, name):
        return getattr(time, name)


made_up, real_time, real_error, logged = Clock(), L.time, L.save_error, []
L.save_error = logged.append
VID, C = "F1_uOZeYLVE", "פיזיקה"

# ---------------------------------------------------------------- 1. which video a link means
Y = "https://www.youtube.com"
links = {f"{Y}/watch?v={VID}": 0, f"{Y}/watch?list=PL1&v={VID}&t=95s": 95, f"youtu.be/{VID}": 0, f"  https://youtu.be/{VID}?si=x&t=1h2m3s ": 3723, f"{Y}/shorts/{VID}": 0,
         f"{Y}/embed/{VID}?start=40": 40, f"{Y}/live/{VID}?t=2m": 120, f"{Y}/v/{VID}": 0, f"{Y}/e/{VID}": 0, f"https://m.youtube.com/watch?v={VID}&t=7": 7,
         f"https://www.youtube-nocookie.com/embed/{VID}": 0, f"HTTPS://YOUTUBE.COM/watch?v={VID}": 0, f"{Y}/watch?v={VID}&t=soon": 0}
got = {u: L.youtube_id(u) for u in links}
check("every form of a YouTube link: its video, and the second it names", got == {u: (VID, t) for u, t in links.items()}, {u: x for u, x in got.items() if x != (VID, links[u])})
others = (None, "", "שיעור", Y, f"{Y}/watch", f"{Y}/watch?v=short", f"{Y}/watch?v={VID}x", f"{Y}/playlist?list={VID}", f"{Y}/@{VID}", f"https://youtube.com.example.com/watch?v={VID}",
          f"https://notyoutube.com/watch?v={VID}", f"https://vimeo.com/{VID}", "https://[x", f"https://[youtube.com/watch?v={VID}")
got = {u: L.youtube_id(u) for u in others}
check("...and what is not one is no video", set(got.values()) == {(None, 0)}, {u: x for u, x in got.items() if x != (None, 0)})
check("an address that is not one: empty parts, not an error", L.link_parts("https://[x").hostname is None and L.link_parts("https://a.b/c").hostname == "a.b")

# ---------------------------------------------------------------- 2. the parts that were transcribed
cov = L.Coverage([[0, 10], ["x", 3], [5], None, (30, 40), [50, 45]])
check("what a damaged file has in it is passed over", cov.spans == [(0.0, 10.0), (30.0, 40.0)], cov.spans)
cov.add(10.8, 20)
check("parts up to a second apart become one, further ones do not", cov.spans == [(0.0, 20), (30.0, 40.0)], cov.spans)
check("how much of a part is done, and in all", (cov.covered(0, 40), cov.covered(20, 30), cov.covered(5, 5), cov.total()) == (0.75, 0.0, 0.0, 30.0), (cov.covered(0, 40), cov.total()))
cov.add(0, 100)
check("a part that covers all the others takes their place", cov.spans == [(0, 100)], cov.spans)

# ---------------------------------------------------------------- 3. the player's reports
L.time = made_up
try:
    k = L.YtClock(70)
    check("before the first report: the place it was opened at, not playing, no page", k.now() == (70.0, False, False) and k.pos_at(made_up.now) is None and k.capture_rect() is None, k.now())
    titles, view = [], {"x": 1}
    k.on_title = titles.append
    rep = {"pos": 70, "playing": True, "rate": 2, "title": " מבוא ", "duration": 600, "view": view}
    k.set(rep)
    made_up.now += 5
    check("between two reports the place goes on, at the speed of the video", k.now() == (80.0, True, True) and k.rate_at(made_up.now) == 2.0, k.now())
    k.set(dict(rep, pos=80))
    check("the name reaches the lecture once, clean", titles == ["מבוא"] and k.title == "מבוא" and k.duration == 600.0, titles)
    v = k.version
    k.set(dict(rep, pos=81))
    same = k.version == v
    k.set(dict(rep, pos=200))
    check("a jump is news for the AI's file, an ordinary report is not", same and k.version == v + 1, (v, k.version))
    where, asked = [], L.screen_rect
    L.screen_rect = lambda v: where.append(v) or {"left": 1}
    try:
        got = [k.capture_rect()]
        k.set(dict(rep, full=True))
        got.append(k.capture_rect())
        k.set(dict(rep, visible=False))
        got.append(k.capture_rect())
        k.set(rep)
        made_up.now += 13
        got.append(k.capture_rect())
    finally:
        L.screen_rect = asked
    check("photographed: the player's place, the whole screen when it is full, nothing when it is hidden or stopped reporting", got == [{"left": 1}, "screen", None, None] and where == [view], (got, where))
    check("...and after 12 seconds with no report nobody knows what plays", k.pos_at(made_up.now) is None and k.now()[1] is False and k.now()[2] is True, k.now())
    bad = [{"pos": "x", "rate": "y", "duration": "z"}, {}, {"pos": None, "playing": True}, {"pos": -5, "playing": True, "rate": 99}, {"pos": 5, "playing": True, "rate": 0.01, "title": "א" * 500}]
    for d in bad:
        k.set(d)
    rows = [x[1:] for x in list(k.anchors)[-2:]]
    check("a report with nonsense in it is no error: what can be used is used, in bounds", rows == [(0.0, True, 4.0), (5.0, True, 0.25)] and len(k.title) == 200 and k.duration == 600.0, (rows, len(k.title), k.duration))
    k.set({"closed": True})
    check("the page was closed: it stops at its place", k.now() == (5.0, False, False) and k.capture_rect() is None, k.now())

    # ---------------------------------------------------------------- 4. what the AI is told
    REL, START = "פיזיקה/מבוא/מבוא.txt", datetime.datetime(2026, 12, 31, 9, 5)
    k = L.YtClock(0)
    old = [(400, "אחרי"), (150, "ישנה"), (170, "לפני ארבע דקות")]
    n = L.YtNow(REL, START, k, f"{Y}/watch?v={VID}", course=C, lines=old, shots=[(300, "פיזיקה/מבוא/שקופיות/b.jpg"), (100, "פיזיקה/מבוא/שקופיות/a.jpg")])
    check("what was there from before is there, in order", [t for t, _ in n.all] == [150, 170, 400] and [t for t, _ in n.shots] == [100, 300], (n.all, n.shots))
    t0 = n.text()
    check("the player is not open yet: said, with no name and no length", "\nסרטון: סרטון יוטיוב (https://" in t0 and "\nאתה כאן: 00:00:00 (בהשהיה) - הנגן סגור\n" in t0 and "השקופית" not in t0
          and t0.endswith("(עוד אין כאן תמלול - החלק הזה עוד לא נוגן)"), t0)
    k.set({"pos": 400, "playing": True, "title": "מבוא", "duration": 3725})
    L.set_language("he")
    n.add(390, "חדשה")
    t = n.text()
    check("the video, the place, the slide of that place", t.startswith("מצב: סרטון יוטיוב - התמלול רץ עכשיו, בנגן של הבנתי (עברית) | קורס: פיזיקה\nסרטון: מבוא (https://") and "\nאתה כאן: 00:06:40 מתוך 01:02:05 (מתנגן)\n" in t
          and f"\nתמלול מלא: {REL} (רק" in t and "השקופית שעל המסך עכשיו: פיזיקה/מבוא/שקופיות/b.jpg (מ-00:05:00)" in t, t)
    check("the 4 minutes before the place, in order, and nothing older", t.split("שלפני המקום שלך:\n")[1].splitlines() == ["[00:02:50] לפני ארבע דקות", "[00:06:30] חדשה", "[00:06:40] אחרי"], t)
    L.set_language("en")
    t = n.text()
    L.set_language("he")
    check("a video in English says so", "(אנגלית)" in t.splitlines()[0], t[:90])
    check("no course: it is not named", "קורס" not in L.YtNow(REL, START, k, "u", course=L.NO_COURSE).text())
    n.pending_s = 9.7
    playing = n.text()
    k.set({"pos": 200, "playing": False})
    check("seconds that are still being transcribed are said, only while it plays", playing.endswith("ממש עכשיו: מה שנאמר ב-9 השניות האחרונות עוד בתמלול.") and "ממש עכשיו" not in n.text(), playing[-90:])
    check("back at an earlier place: that place's slide and text, not the newest", "/a.jpg (מ-00:01:40)" in n.text() and "חדשה" not in n.text() and "לפני ארבע" in n.text() and "(בהשהיה)" in n.text(), n.text())
    n.pending_s = 0
    # a picture gets the video's time; with no report at that moment, the last place
    at = made_up.now
    pos = n.add_shot(at, "c.jpg"), n.add_shot(at + 60, "d.jpg")
    check("a picture is kept at the video's time", pos == (200, 200.0) and [r for _, r in n.shots][1:3] == ["c.jpg", "d.jpg"] and (200, "[צילום מסך: c.jpg]") in n.all, (pos, n.shots))
    check("...and is found near its place", n.shot_near(215, 20) and not n.shot_near(240, 20) and n.slide_at(99) is None and n.slide_at(99.6) == (100, "פיזיקה/מבוא/שקופיות/a.jpg"))

    wrote, real_write = [], L.write_now_file
    L.write_now_file = lambda text: wrote.append(text) or True
    try:
        n.write()
        n.write()
        one = len(wrote)
        k.set({"pos": 900, "playing": True})
        n.write()
        n.write()
    finally:
        L.write_now_file = real_write
    check("written again when the place in the video changed, not when nothing did", one == 1 and len(wrote) == 2 and "00:15:00" in wrote[1], (one, len(wrote)))
finally:
    L.time = real_time

server = [v for v in vars(M).values() if isinstance(v, type) and hasattr(v, "now_status")][0]
library = [v for v in vars(M).values() if isinstance(v, type) and hasattr(v, "now_text")][0]
s = server.__new__(server)
s.lib = library.__new__(library)
s.lib.root = L.LIB_DIR
k = L.YtClock(0)
k.set({"pos": 400, "playing": True, "title": "מבוא"})
n = L.YtNow(REL, START, k, "u", course=C, shots=[(300, "פיזיקה/מבוא/שקופיות/b.jpg")])
n.write()
body = s.lib.now_text()
check("the connector reads a video, its course, transcript and slide", 'צופה עכשיו בהקלטה או בסרטון בקורס "פיזיקה"' in s.now_status(body) and M.NOW_SLIDE.search(body).group(1) == "פיזיקה/מבוא/שקופיות/b.jpg"
      and M.NOW_TRANSCRIPT.search(body).group(1) == REL, (s.now_status(body), body))
check("a file like this one left by a crash is known at the next start", body.startswith(L.NOW_RUNNING))
n.finish(REL)
body = s.lib.now_text()
check("the video was stopped: the file says so, with its name and where", "אין כרגע הרצאה חיה" in s.now_status(body) and f"הסרטון האחרון: מבוא - נעצר ב-00:06:40. תמלול: {REL}" in body and n.stop_evt.is_set(), body)

# ---------------------------------------------------------------- 5. the lecture's files
HEAD = "# תמלול סרטון יוטיוב (עברית) - https://www.youtube.com/watch?v={0} | מזהה: {0} | התחלה 2026-12-30 10:00 | קורס: פיזיקה"


def lecture(name, text, state=None):
    d = os.path.join(L.LIB_DIR, C, name)
    os.makedirs(d, exist_ok=True)
    write(L.lecture_txt(d), text)
    if state is not None:
        write(os.path.join(d, L.YT_STATE), state if isinstance(state, str) else json.dumps(state))
    return d


check("no course yet: no lecture of the video", L.find_yt_lecture("אין כזה", VID) is None)
lecture("אחר", HEAD.format("AAAAAAAAAAA") + "\n")
lecture("חיה", f"# תמלול הרצאה (עברית) - התחלה 2026-12-30 10:00\nמזהה: {VID}\n")
os.makedirs(os.path.join(L.LIB_DIR, C, "ריקה"), exist_ok=True)
check("only a lecture of this very video is it", L.find_yt_lecture(C, VID) is None, L.find_yt_lecture(C, VID))
TEXT = HEAD.format(VID) + "\n" + L.YT_TITLE + "מבוא\n[00:00:05] שורה א\n[00:01:40] [צילום מסך: שקופיות/a.jpg]\n[01:00:02] שורה ב\nלא שורה\n# סוף: 10:30\n"
d = lecture("מבוא", TEXT, {"covered": [[0, 50], [3600, 3610]], "pos": 77.5, "seen": [[0, 20]]})
check("...found by the video in its first line", L.find_yt_lecture(C, VID) == d, L.find_yt_lecture(C, VID))
lines, shots, cov, pos, title, seen, unread = L.read_yt_lecture(d)
REL_A = "פיזיקה/מבוא/שקופיות/a.jpg"
check("read back: the lines, the slides with their place in the library, the name", lines == [(5, "שורה א"), (100, f"[צילום מסך: {REL_A}]"), (3602, "שורה ב")] and shots == [(100, REL_A)] and title == "מבוא"
      and unread is False, (lines, shots, title, unread))
check("...what was transcribed, what was watched, and the place", cov.spans == [(0, 50), (3600, 3610)] and seen.spans == [(0, 20)] and pos == 77.5, (cov.spans, seen.spans, pos))
for what, state in (("no file of the place", None), ("a damaged one", '{"covered": [['), ("one with something else in it", "[1, 2]")):
    d2 = lecture(f"בלי {what}", TEXT, state)
    _, _, cov, pos, _, seen, unread = L.read_yt_lecture(d2)
    check(f"{what}: where there is text it is transcribed, and around a slide it was watched", cov.spans == [(5, 13), (3602, 3610)] and seen.spans == [(5, 13), (97, 103), (3602, 3610)] and pos == 0 and not unread,
          (cov.spans, seen.spans, pos))

real_held = L.read_held


def held(path, *a, **k):
    raise PermissionError(13, "held")


logged.clear()
L.read_held = held
try:
    got = L.read_yt_lecture(d)
finally:
    L.read_held = real_held
check("held by another program: that is said, it is not an empty lecture", got[6] is True and got[0] == [] and logged == ["read youtube transcript", "read youtube place"], (got[6], logged))

L.save_yt_state(d, L.Coverage([[0, 12.345]]), 12.345, L.Coverage([[1, 2]]))
check("the place is kept in tenths of a second", json.loads(L.read_held(os.path.join(d, L.YT_STATE))) == {"covered": [[0.0, 12.3]], "pos": 12.3, "seen": [[1.0, 2.0]]}, L.read_held(os.path.join(d, L.YT_STATE)))

ends = {}
for at, length in ((589, 600), (590, 600), (600, 600), (590, 0)):
    k = L.YtClock()
    k.set({"pos": at, "duration": length})
    ends[at, length] = L.yt_place(k)
check("left in the last 10 seconds it opens at the beginning the next time; before them, or when the length is not known, at its place",
      ends == {(589, 600): 589, (590, 600): 0, (600, 600): 0, (590, 0): 590}, ends)

messy = [HEAD.format(VID), "[00:00:09] ג", "[00:00:05] א", L.YT_TITLE + "מבוא", "[00:00:05] ב", "# סוף: 09:00", "[01:00:00] ד", L.YT_TITLE + "ישן", "[00:59:59] לפני", "# סוף: 10:00"]
p = os.path.join(TMP, "t.txt")
write(p, "\n".join(messy) + "\n")
L.tidy_yt_transcript(p)
rows = read(p).splitlines()
check("put in order: one header, one name, the lines by the video's time (as they were written, in the same second), one end",
      rows[:-1] == [messy[0], messy[3], "[00:00:05] א", "[00:00:05] ב", "[00:00:09] ג", "[00:59:59] לפני", "[01:00:00] ד"] and rows[-1].startswith("# סוף: ") and read(p).endswith("\n"), rows)
write(p, HEAD.format(VID) + "\n[00:00:01] א\n")
L.tidy_yt_transcript(p)
check("...a video with no name has no empty name", L.YT_TITLE not in read(p) and read(p).splitlines()[1] == "[00:00:01] א", read(p))
before, real_replace = read(p), os.replace
logged.clear()
os.replace = held
try:
    L.tidy_yt_transcript(p)
finally:
    os.replace = real_replace
check("...one that another program holds stays whole as it was, and it is in the error log", read(p) == before and logged == ["tidy youtube transcript"], (read(p), logged))
L.tidy_yt_transcript(os.path.join(TMP, "אין.txt"))
check("...and one that is not there is no error", not os.path.exists(os.path.join(TMP, "אין.txt")))

# ---------------------------------------------------------------- 6. Windows: the place of a window (only read; nothing is opened or moved)
if os.name == "nt":
    real_title = L.is_page_title
    L.is_page_title = lambda t: bool(t)
    try:
        wins = L._page_windows()
    finally:
        L.is_page_title = real_title
    seen_by_mask = {tuple(r) for _t, _e, r in L._visible_windows() if r}
    check("Windows: the places of windows on the screen are read", all(len(w) == 4 and w[2] >= w[0] and w[3] >= w[1] for w in wins) and bool(wins) >= bool(seen_by_mask), (wins, seen_by_mask))

L.save_error = real_error
print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
