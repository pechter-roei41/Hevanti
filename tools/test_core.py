"""The core of Hevanti: the marks (★ / ?) and what the floating window and the settings rely on
(System/Program/live_transcribe.py). No browser needed, any OS:
  python3 tools/test_core.py"""
import io
import json
import os
import sys
import tempfile
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ["BZM_DATA_DIR"] = os.path.join(TMP, "data")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "local")
os.environ["BZM_NO_BROWSER"] = "1"
os.makedirs(os.environ["BZM_DATA_DIR"])
os.makedirs(os.environ["LOCALAPPDATA"])
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)
import _disk  # noqa: E402  (tools/_disk.py: the tests' own free space, HEVANTI_TEST_DISK_FREE_MB)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


L.LIB_DIR = os.path.join(TMP, "lib")
os.makedirs(L.LIB_DIR)
C = "חשבון אינפיניטסימלי"
L.create_course(C)

# ---- a recording's marks: kept in סימונים.json in the lecture's folder ----
lec = os.path.join(L.course_dir(C), "הרצאה 1")
os.makedirs(lec)
with open(os.path.join(lec, "הרצאה 1.txt"), "w", encoding="utf-8") as f:
    f.write("[09:01:00 | +0:01:00] שלום לכולם\n[09:02:00 | +0:02:00] היום נדבר על אינטגרלים\n")


class Rec:
    def __init__(self, d, pos):
        self.dir, self.pos, self.lock, self.marks = d, pos, threading.Lock(), None


L.APP = getattr(L, "APP", None) or L.App()
rec = Rec(lec, None)
r = L.mark_recording(rec, "לא הבנתי")
check("a mark before the recording has a place: refused, nothing written", not r["ok"] and L.read_marks(lec) == [], r)
rec.pos = 125.46
r = L.mark_recording(rec, "לא הבנתי")
check("mark: saved with the place (rounded) and the kind", r["ok"] and L.read_marks(lec) == [{"t": 125.5, "kind": "לא הבנתי"}], (r, L.read_marks(lec)))
rec.pos = 300
L.mark_recording(rec, "חשוב")
kinds = [(m["t"], m["kind"]) for m in L.read_marks(lec)]
check("a second mark is added, the first stays", kinds == [(125.5, "לא הבנתי"), (300.0, "חשוב")], kinds)
check("the recording's cache is updated (the player shows it at once)", [m["kind"] for m in rec.marks] == ["לא הבנתי", "חשוב"], rec.marks)
with open(os.path.join(lec, L.MARKS_NAME), "w", encoding="utf-8") as f:
    json.dump({"marks": [{"t": 5, "kind": "חשוב"}, {"kind": "x"}, "junk", {"t": "bad"}]}, f)
check("broken entries in the marks file are ignored", [m["t"] for m in L.read_marks(lec)] == [5], L.read_marks(lec))
check("no marks file: no marks", L.read_marks(os.path.join(TMP, "nowhere")) == [])
with open(os.path.join(lec, L.MARKS_NAME), "w", encoding="utf-8") as f:
    json.dump({"marks": [{"t": 125.5, "kind": "לא הבנתי"}, {"t": 300, "kind": "חשוב"}]}, f)

# a marks file that cannot be read is not an empty one: the next mark was written over it, and the marks from before were lost (26.12.2026)
OLD = json.dumps({"marks": [{"t": 5, "kind": "חשוב"}, {"t": 9, "kind": "חשוב"}]}, ensure_ascii=False)


def marks_case(name, body):
    """A lecture whose marks file holds `body`. -> (folder, the file)."""
    d = os.path.join(TMP, "marks", name)
    os.makedirs(d)
    p = os.path.join(d, L.MARKS_NAME)
    with open(p, "w", encoding="utf-8") as f:
        f.write(body)
    return d, p


def held_open(path, times):
    """open() as live_transcribe sees it: reading `path` fails `times` times (another program holds it)."""
    left = [times]

    def fake(f, mode="r", *a, **k):
        if str(f) == path and "r" in mode and left[0] > 0:
            left[0] -= 1
            raise PermissionError(13, "held")
        return open(f, mode, *a, **k)
    return fake


for name, body in (("cut", OLD[:-12]), ("list", "[1]"), ("number", '{"marks": 3}')):
    d, p = marks_case(name, body)
    try:
        r, seen = L.mark_recording(Rec(d, 70), "חשוב"), L.read_marks(d)
    except Exception as ex:
        r, seen = {"ok": repr(ex)}, None
    kept = [open(os.path.join(d, x), encoding="utf-8").read() for x in os.listdir(d) if x != L.MARKS_NAME]
    check(f"a damaged marks file ({name}): the new mark is saved, and the damaged file is kept beside it as it was",
          r["ok"] is True and [m["t"] for m in seen] == [70.0] and kept == [body], (r, seen, kept))

real_sleep, L.time.sleep = L.time.sleep, lambda s: None
try:
    d, p = marks_case("held", OLD)
    L.open = held_open(p, 2)
    r = L.mark_recording(Rec(d, 70), "חשוב")
    del L.open
    check("a marks file held for a moment: the new mark is added to the ones from before", r["ok"] and [m["t"] for m in L.read_marks(d)] == [5, 9, 70.0], (r, L.read_marks(d)))
    d, p = marks_case("held for good", OLD)
    rec5 = Rec(d, 70)
    L.open = held_open(p, 99)
    r = L.mark_recording(rec5, "חשוב")
    del L.open
    check("...held for good: said that it was not saved, and the file is not touched",
          r["ok"] is False and r["error"] and os.listdir(d) == [L.MARKS_NAME] and open(p, encoding="utf-8").read() == OLD and rec5.marks is None, (r, os.listdir(d)))
finally:
    L.time.sleep = real_sleep
    if "open" in vars(L):
        del L.open

d, p = marks_case("two at once", OLD)
L.open = held_open(p, 2)   # (both presses find the file held, and wait for it together)
two = [threading.Thread(target=L.mark_recording, args=(Rec(d, t), "חשוב")) for t in (70, 80)]
for x in two:
    x.start()
for x in two:
    x.join()
del L.open
check("two marks at once (the button and Ctrl+Alt+M): both are saved", sorted(m["t"] for m in L.read_marks(d)) == [5, 9, 70.0, 80.0], L.read_marks(d))

# ---- a live lecture's marks: a line "[סימון: ...]" in its transcript ----
lec2 = os.path.join(L.course_dir(C), "הרצאה 2")
os.makedirs(lec2)
with open(os.path.join(lec2, "הרצאה 2.txt"), "w", encoding="utf-8") as f:
    f.write("[09:01:00 | +0:01:00] משוואה דיפרנציאלית\n[09:02:00 | +0:02:00] מפרידים משתנים\n"
            "[09:03:00 | +0:03:00] ואז עושים אינטגרציה\n[09:03:30 | +0:03:30] [סימון: לא הבנתי]\n")

marks = L.course_marks(C)
got = sorted((m["title"], m["kind"]) for m in marks)
check("course marks: all three", set(got) == {("הרצאה 1", "לא הבנתי"), ("הרצאה 1", "חשוב"), ("הרצאה 2", "לא הבנתי")} and len(got) == 3, got)
live = [m for m in marks if m["title"] == "הרצאה 2"][0]
first = sorted((m for m in marks if m["title"] == "הרצאה 1"), key=lambda m: m["t"])
check("a mark in a live transcript: what was said just before it", "אינטגרציה" in live["said"] and "מפרידים" in live["said"], live)
check("a mark in a live transcript: its time", live["t"] > 0 and live["c"], live)
check("a recording's mark: the time it was marked at", [m["t"] for m in first] == [125.5, 300], first)
check("course marks: a course without marks, or an unknown one, is empty",
      L.course_marks("קורס אחר") == [], L.course_marks("קורס אחר"))
v = L.transcript_view(first[0]["f"])
notes = [x.get("note") for x in v["lines"] if x.get("note")]
check("the transcript of a recording shows its marks as notes", "סימון: לא הבנתי" in notes and "סימון: חשוב" in notes, notes)

# ---- over HTTP: what the floating window and the app ask ----
srv = L.AppServer()
check("the local server starts", srv.start())
base = srv.url.rstrip("/")


def get(path):
    with urllib.request.urlopen(base + path, timeout=10) as r:
        return r.status, r.read()


def post(d):
    q = urllib.request.Request(base + "/api/cmd", json.dumps(d).encode(), {"Content-Type": "application/json", "X-BZM": "1"})
    with urllib.request.urlopen(q, timeout=10) as r:
        return json.loads(r.read())


import urllib.parse  # noqa: E402

st, body = get("/api/marks?c=" + urllib.parse.quote(C))
d = json.loads(body)
check("/api/marks returns the course's marks", st == 200 and len(d["marks"]) == 3, d)
check("/api/marks for a missing course: empty, not an error", json.loads(get("/api/marks?c=" + urllib.parse.quote("אין"))[1])["marks"] == [])
st, body = get("/mini")
check("the floating window is served, with the ★ button (no '?') and the question box",
      st == 200 and b"markImp" in body and b"markLost" not in body and b"BZMAsk" in body)
st, body = get("/")
check("the app page has the ★ button and no 'לא הבנתי' button", st == 200 and b'id="markImp"' in body and b'id="markLost"' not in body)
# only ★ is made now: whatever kind an older page sends, a live lecture gets "חשוב"
got_kinds = []


class FakeSession:
    done, ready, kind, mark_fn = False, True, "live", staticmethod(lambda k: got_kinds.append(k))


old_session = L.APP.session
L.APP.session = FakeSession()
r1, r2 = post({"action": "mark", "kind": "lost"}), post({"action": "mark", "kind": "important"})
L.APP.session = old_session
check("a mark of an older page ('lost') is a ★ too, and so is 'important'", got_kinds == ["חשוב", "חשוב"] and r1["ok"] and r2["ok"], (got_kinds, r1, r2))
st, body = get("/ask.js")
check("the ask box script is served", st == 200 and b"window.BZMAsk" in body)
app = json.loads(get("/api/app")[1])
mir = json.loads(get("/api/mirror")[1])
check("answers are inside Hevanti only (24.12.2026): no setting shows copy buttons or puts an AI window on a third of the screen",
      "external" not in app["math"] and "external_ai" not in mir and "place_ai" not in mir and not hasattr(L, "place_window_left_third"), (app["math"], mir))
req = urllib.request.Request(base + "/api/cmd", json.dumps({"action": "check_updates", "on": True}).encode(), {"Content-Type": "application/json"})
try:
    urllib.request.urlopen(req, timeout=10)
    refused = False
except urllib.error.HTTPError as e:
    refused = e.code in (400, 403)
check("the floating window's browser profile is on this computer (LOCALAPPDATA), not in Documents",
      L.mini_profile_dir().startswith(os.environ["LOCALAPPDATA"]) and not L.mini_profile_dir().startswith(L.DATA_DIR))
old = os.path.join(L.DATA_DIR, "mini-profile")
os.makedirs(os.path.join(old, "Default"), exist_ok=True)
open(os.path.join(old, "Default", "Cookies"), "w").close()
held = open(os.path.join(old, "lockfile"), "w")   # its browser is still running
if os.name == "nt":
    check("the old profile in Documents is kept while its browser is running", L.drop_old_mini_profile() is False and os.path.isdir(old))
held.close()
check("...and deleted once it is not", L.drop_old_mini_profile() is True and not os.path.isdir(old))
L.ERROR_LOG = os.path.join(TMP, "error_log.txt")
home = os.path.expanduser("~")
with open(L.ERROR_LOG, "w", encoding="utf-8") as f:
    f.write(f"\n--- 2026-11-05 10:00:00 (גרסה 2.10) yt ---\nOSError: cannot open {home}\\Documents\\x.txt\n")
s0 = L.load_settings().get("math")
L.save_settings(math={"key": "plain:AIzaTOPSECRET123", "on": True})
diag = json.loads(get("/api/diag")[1])
txt = diag["text"]
check("report a problem: the version, the computer and the newest error", L.VERSION in txt and "Windows" in txt and "OSError" in txt, txt[:300])
_real_mail = L.REPORT_EMAIL
L.REPORT_EMAIL = "support@example.test"   # (made up: the real address is set when Hevanti has one)
diag2 = json.loads(get("/api/diag")[1])
L.REPORT_EMAIL = _real_mail
check("report a problem: the support address comes with it (when there is one), and is not inside the details", diag2.get("mail") == "support@example.test" and "support@example.test" not in diag2["text"] and diag2.get("version") == L.VERSION, diag2.get("mail"))
check("report a problem: the support address of Hevanti is the one in the program, and no personal address", L.REPORT_EMAIL == "hevanti.support@gmail.com" and "pechter" not in L.REPORT_EMAIL.lower() and diag.get("mail") == L.REPORT_EMAIL, (L.REPORT_EMAIL, diag.get("mail")))
check("report a problem: never the key", "AIzaTOPSECRET123" not in txt and "plain:" not in txt and "מפתח Gemini: יש" in txt)
check("report a problem: the user's own folder name is hidden", home not in txt and "%USERPROFILE%" in txt, txt[-200:])
check("report a problem: the link opens a new GitHub issue", diag["issues"].endswith("/issues/new"))
L.save_settings(math=s0 or {})
import datetime  # noqa: E402
ln = L.LiveNow("a/b.txt", datetime.datetime.now(), course=C)
ln.add(time.time() - 20, "מה שכבר נכתב")
ln.pending_s = 14.0   # no GPU: 14 s heard, not transcribed yet, and no draft of them
old_live, L.APP.live = L.APP.live, ln
ctx = L.mini_context("מה הוא אמר עכשיו?")
check("no GPU, a question: Gemini is told the last 14 seconds may be missing", "14 השניות האחרונות עוד לא תומלל" in ctx and "מה שכבר נכתב" in ctx, ctx[-300:])
ln.set_draft("המשפט האחרון")   # with a draft (a GPU): it is there, no note
ctx = L.mini_context("מה הוא אמר עכשיו?")
check("...with a draft: the draft, and no note", "ממש עכשיו, עוד לא סופי: המשפט האחרון" in ctx and "עוד לא תומלל" not in ctx, ctx[-300:])
ln.set_draft("")
ln.pending_s = 1.0
check("...nothing missing: no note", ln.missing_note() == "")
L.APP.live = old_live
s1 = L.load_settings().get("math")
check("own instructions: none by default - the answers use only the fixed ones", L.tutor_system() == L.TUTOR_SYSTEM)
check("the answers carry their sources: the time of the transcript line, in brackets, only a time that was sent",
      "מקורות" in L.TUTOR_SYSTEM and "[00:20:44]" in L.TUTOR_SYSTEM and "אל תכתוב שעה שלא מופיעה" in L.TUTOR_SYSTEM and "לפני דקה" in L.TUTOR_SYSTEM)
r = L.math_set({"notes": "  תענה בשורה אחת.\n\nבלי נוסחאות.  "})
check("own instructions: saved (spaces tidied) and shown to the page", r["ok"] and r["math"]["notes"] == "תענה בשורה אחת. בלי נוסחאות.", r.get("math"))
sys_text = L.tutor_body({"question": "מה זה?"})["systemInstruction"]["parts"][0]["text"]
check("own instructions: added after the fixed ones, which stay (including never inventing what was said)",
      sys_text.startswith(L.TUTOR_SYSTEM) and sys_text.endswith("תענה בשורה אחת. בלי נוסחאות.") and "לעולם אל תמציא" in sys_text and "לא מבטלות את הכלל" in sys_text, sys_text[-200:])
check("slide reading: the prompt forbids guessing formulas and asks for an empty answer when unreadable",
      "Never guess" in L.MATH_PROMPT and "invent" in L.MATH_PROMPT and "photo of a classroom" in L.MATH_PROMPT
      and L.MATH_PROMPT.rstrip().endswith(L.MATH_EMPTY))
check("tutor: text read from a slide is automatic, not a source against the transcript",
      "אוטומטית" in L.TUTOR_SYSTEM and "התמלול קובע" in L.TUTOR_SYSTEM and "לא מובטח" in L.TUTOR_SYSTEM)
check("own instructions: with a task for a whole lecture too", L.tutor_system(True).startswith(L.TUTOR_SYSTEM + L.TUTOR_TASK))
L.math_set({"notes": "א" * 900})
check("own instructions: at most 500 characters", len(L.math_settings()["notes"]) == L.NOTES_MAX == 500)
r = L.math_set({"notes": "   "})
check("own instructions: an empty text removes them", "notes" not in L.math_settings() and r["math"]["notes"] == "" and L.tutor_system() == L.TUTOR_SYSTEM)
L.save_settings(math=s1 or {})
L.set_language("he")
check("transcription model: Hebrew uses the Hebrew-tuned one (no small model: its Hebrew is poor)", "ivrit-ai/whisper-large-v3-turbo-ct2" in L.MODELS[0] and "small" not in L.MODELS, L.MODELS)
L.set_language("en")
check("transcription model: English uses large-v3-turbo", L.MODELS == ["large-v3-turbo"], L.MODELS)
L.set_language("he")
tsv = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n" + \
    "".join(f"5\t1\t1\t1\t1\t{i}\t0\t0\t1\t1\t{c}\tw{i}\n" for i, c in enumerate([96, 92, 90, 20, 30]))
st = L.ocr_stats(tsv)
check("slides: Tesseract's confidences are summed up", st["words"] == 5 and abs(st["mean"] - 65.6) < 0.1 and st["low"] == 0.4, st)
clean = {"words": 40, "mean": 92.0, "low": 0.03}
check("slides: clean printed text is not sent to Gemini", L.slide_needs_ai("Introduction\nThe course covers limits and series", clean, 0.2) is False)
check("slides: a formula is sent", L.slide_needs_ai("f(z) = u + iv\nu_x = v_y", clean, 0.2) is True)
check("slides: handwriting (Tesseract is unsure) is sent", L.slide_needs_ai("x 1 l", {"words": 12, "mean": 48.0, "low": 0.6}, 0.1) is True)
check("slides: a board with almost no text is sent", L.slide_needs_ai("", {"words": 0, "mean": 0.0, "low": 0.0}, 0.05) is True)
check("slides: an empty screen is not sent", L.slide_needs_ai("", {"words": 0, "mean": 0.0, "low": 0.0}, 0.0) is False)
rd = L.MathReader()
rd.order, rd.model = ["gemini-3.6-flash", "gemini-flash-latest", "gemini-flash-lite-latest"], "gemini-3.6-flash"
check("reading goes to the light model first; questions keep the strong one first",
      rd.models_to_try("k", prefer_lite=True)[0] == "gemini-flash-lite-latest" and rd.models_to_try("k")[0] == "gemini-3.6-flash")
L.log_tokens("gemini-flash-lite-latest", {"totalTokenCount": 9}, 10, True, time.time(), kind="read")
L.log_tokens("", None, 0, True, time.time(), kind="skip")
L.log_tokens("gemini-3.6-flash", {"totalTokenCount": 9}, 10, True, time.time())
L.log_tokens("gemini-3.6-flash", None, 10, False, time.time(), True)
L._USAGE["at"] = 0
ut = L.usage_today()
check("today's counts: questions, slides read, slides not sent, quota", ut == {"asks": 1, "reads": 1, "skipped": 1, "failed": 1, "quota": 1}, ut)
# is the lecture over? (16.12.2026): asked after a quarter of an hour with no new line and nothing playing; "continue" starts the count again
check("idle: not before a quarter of an hour", not L.idle_ask_due(1000.0, 0.0, 1000.0 + L.IDLE_ASK_S - 1, False))
check("idle: after it, asked", L.idle_ask_due(1000.0, 0.0, 1000.0 + L.IDLE_ASK_S, False))
check("idle: not while something plays on the computer", not L.idle_ask_due(1000.0, 0.0, 1000.0 + 2 * L.IDLE_ASK_S, True))
check("idle: 'continue' waits another quarter of an hour", not L.idle_ask_due(1000.0, 5000.0, 5000.0 + L.IDLE_ASK_S - 1, False)
      and L.idle_ask_due(1000.0, 5000.0, 5000.0 + L.IDLE_ASK_S, False))
import types as _ty  # noqa: E402
_lv2 = _ty.SimpleNamespace(info={"idle_ask": L.IDLE_NOTICE})
_old_live2, L.APP.live = L.APP.live, _lv2
try:
    _r = L.APP.command({"action": "idle_continue"})
    check("idle: 'continue' hides the question and starts the count again", _r.get("ok") and _lv2.info["idle_ask"] is None and time.time() - _lv2.info["idle_from"] < 5, _lv2.info)
finally:
    L.APP.live = _old_live2
_tim = L._toast_image("ההרצאה נגמרה? לעצירה: כאן", 1.0, False, "pause")
check("idle: the message above the round button draws (a pause chip)", _tim[1] > 50 and _tim[2] > 5, _tim[1:])
# a ★ that waits for its line is in /api/live at once, as the time it was pressed (16.12.2026)
import types as _ty  # noqa: E402
_t0 = datetime.datetime(2026, 12, 16, 9, 31, 5).timestamp()
_lv = _ty.SimpleNamespace(lock=threading.Lock(), all=[], draft="", pending_s=0.0, lag=0.0, lag_show=0, load=0.0, fast=False, shot=None,
                          info={}, ended=False, marks_waiting=[(_t0 + 7, "[סימון: חשוב]"), (_t0, "[סימון: חשוב]")])
_old_live, L.APP.live = L.APP.live, _lv
try:
    check("live: the waiting ★ go with the screen's lines, by the time they were pressed", L.live_state(0).get("marks") == ["09:31:05", "09:31:12"], L.live_state(0).get("marks"))
    _lv.marks_waiting = []
    check("live: none waiting, none shown", L.live_state(0).get("marks") == [])
finally:
    L.APP.live = _old_live
# what a question was, in the log (16.12.2026): a question, "what did I miss" with its minutes, a whole-lecture task; never any content
check("token log: ask_what tells a question, 'what I missed' and a task apart",
      L.ask_what({}) == "ask" and L.ask_what({"minutes": 7}) == "missed:7" and L.ask_what({}, 15) == "missed:15"
      and L.ask_what({"task": "summary"}) == "task:summary" and L.ask_what({"minutes": "x"}) == "ask")
L.log_tokens("gemini-3.6-flash", {"totalTokenCount": 9}, 10, True, time.time(), what="missed:7")
last = json.loads(open(os.path.join(L.LOCAL_DIR, "tokens.jsonl"), encoding="utf-8").read().splitlines()[-1])
check("token log: the row holds 'what' and still no question, answer or slide", last.get("what") == "missed:7" and set(last) <= {
      "t", "kind", "model", "ok", "quota", "sec", "chars", "img", "prompt", "out", "thoughts", "total", "what"}, last)
# the size of a question in the log: the text and the slide's picture apart (17.12.2026: "274,000 characters of context" was the picture)
_body = {"systemInstruction": {"parts": [{"text": "abc"}]}, "contents": [{"role": "user", "parts": [
    {"inline_data": {"mime_type": "image/png", "data": "A" * 4000}}, {"text": "hello"}]}]}
check("token log: body_size counts text and picture bytes apart", L.body_size(_body) == (8, 3000), L.body_size(_body))
L.log_tokens("gemini-3.6-flash", None, L.body_size(_body), False, time.time(), what="ask")
last = json.loads(open(os.path.join(L.LOCAL_DIR, "tokens.jsonl"), encoding="utf-8").read().splitlines()[-1])
check("token log: 'chars' is the text only, 'img' the picture", last.get("chars") == 8 and last.get("img") == 3000, last)
_src = L.inspect.getsource(L.make_handler) if hasattr(L, "inspect") and hasattr(L, "make_handler") else _parts.source()
_ask_src = _src[_src.index("def _ask(self, d):"):_src.index("ld_at_start = tutor_lecture_dir(d)")]
check("a question with no answer is written to the error log (what failed and how long, never the question)",
      'save_error_text("שאלה בלי תשובה"' in _ask_src and "question" not in _ask_src[_ask_src.index('save_error_text("שאלה בלי תשובה"'):][:300], _ask_src[-600:])
L._USAGE["at"] = 0
check("report: today's failed tries are counted", "1 ניסיונות שנכשלו" in L.diag_text() or "2 ניסיונות שנכשלו" in L.diag_text(), [x for x in L.diag_text().splitlines() if "Gemini היום" in x])
L._USAGE["at"] = 0
# ---- the keyboard shortcuts keep listening: a slow beep (a Bluetooth device) or a slow mark must not stop them ----
gate = threading.Event()
orig_mark, orig_toggle = L.PauseHotkey._mark, L.PauseHotkey._toggle
L.PauseHotkey._mark = lambda self: gate.wait(5)
L.PauseHotkey._toggle = lambda self: gate.wait(5)
t0 = time.time()
hk = L.PauseHotkey()
hk.mark()
hk.toggle()
check("hotkeys: a mark and a pause return at once (they run on their own thread, the message loop keeps listening)", time.time() - t0 < 0.5, time.time() - t0)
gate.set()
L.PauseHotkey._mark, L.PauseHotkey._toggle = orig_mark, orig_toggle
# ---- the count of marks that the small window watches ----
a0 = L.APP.mark_n if getattr(L, "APP", None) is not None else 0
check("a refused mark (nothing is running) does not count", (lambda r: r.get("ok") is False and L.APP.mark_n == a0)(L.APP.mark_moment("important")) if getattr(L, "APP", None) is not None else True)
# ---- a live question does not wait long to find the models ----
seen_timeouts = []
orig_call, orig_models, orig_cands = L.gemini_call, L.gemini_models, L.gemini_candidates
L.gemini_models = lambda key, timeout=30: ["gemini-flash-latest"]
L.gemini_candidates = lambda models: ["gemini-flash-latest", "gemini-flash-lite-latest"]
L.gemini_call = lambda path, key, body, timeout=None, **kw: (seen_timeouts.append(timeout), {"candidates": []})[1]
r1 = L.MathReader()
r1.restore = lambda key: False
try:
    r1.models_to_try("k", quick=True)
    quick_t = list(seen_timeouts)
    del seen_timeouts[:]
    r2 = L.MathReader()
    r2.restore = lambda key: False
    r2.models_to_try("k")
    slow_t = list(seen_timeouts)
finally:
    L.gemini_call, L.gemini_models, L.gemini_candidates = orig_call, orig_models, orig_cands
check("a live question looks for the models for PROBE_LIVE_S at most; other callers for the usual 20 s",
      quick_t and all(x == L.PROBE_LIVE_S for x in quick_t) and slow_t and all(x == 20 for x in slow_t), (quick_t, slow_t))
# ---- the message above the floating button (Windows draws it; the picture and the place are made here, and can be checked anywhere) ----
im, tw_, th_ = L._toast_image("סומן", 1.0, False)
imd, _, _ = L._toast_image("סומן", 1.0, True)
im2, tw2, th2 = L._toast_image("סומן", 2.0, False)
chip = tuple(im.getpixel((tw_ - 17, 22))[:3])   # (inside the chip, to the side of the star)
chip_dark = tuple(imd.getpixel((tw_ - 17, 22))[:3])
check("floating-button message: a card of a sensible size, bigger on a scaled screen", 80 <= tw_ <= 140 and 36 <= th_ <= 50 and tw2 > tw_ * 1.8 and th2 > th_ * 1.8, (tw_, th_, tw2, th2))
check("floating-button message: the chip behind the star is the highlighter colour (light), and a darker one at night", chip == (247, 221, 123)
      and chip_dark == (89, 78, 37), (chip, chip_dark))
check("floating-button message: the corners are see-through (a rounded card)", im.getpixel((0, 0))[3] == 0 and im.getpixel((tw_ // 2, th_ // 2))[3] == 255)
class _Area:
    left, top, right, bottom = 0, 0, 1920, 1040
bx, by = L._mini_btn_xy(_Area, "br", 56, 12)
x1, y1 = L._toast_xy(bx, by, 56, tw_, th_, "br", _Area)
x2, y2 = L._toast_xy(bx, by, 56, tw_, th_, "tr", _Area)
x3, _ = L._toast_xy(0, by, 56, tw_, th_, "bl", _Area)
check("floating-button message: above the button for a bottom corner, below it for a top one, and never off the screen",
      y1 + th_ <= by and y2 >= by + 56 and x1 >= 0 and x1 + tw_ <= 1920 and x3 >= 0, (x1, y1, x2, y2, x3))
# ---- the floating button stays (12.11.2026): with a lecture, while it stops, and with none; only the setting turns it off ----
class _FakeSess:
    kind, ready, done = "live", True, False
    def __init__(self):
        self.stop = threading.Event()
old_session = L.APP.session
L.APP.session = fs = _FakeSess()
try:
    L.save_settings(mini_button=True)
    states = [L.mini_button_wanted()]
    fs.ready = False
    states.append(L.mini_button_wanted())   # (the model is still loading)
    fs.ready = True
    fs.stop.set()
    states.append(L.mini_button_wanted())   # (stop pressed: it stays)
    fs.done = True
    states.append(L.mini_button_wanted())   # (saved)
    L.APP.session = None
    states.append(L.mini_button_wanted())   # (no lecture)
    keeps = L._button_keeps_running() if os.name == "nt" else True
    L.save_settings(mini_button=False)   # (an old setting from before 30.11.2026: ignored)
    states.append(L.mini_button_wanted())
    keeps_off = L._button_keeps_running() if os.name == "nt" else True
    L.APP.command({"action": "mini_button", "on": False})   # (an old open page: changes nothing)
    states.append(L.mini_button_wanted())
    L.save_settings(mini_button=True)
finally:
    L.APP.session = old_session
check("floating button: it stays with a lecture, while it stops, after it is saved and with no lecture; it cannot be turned off (an old 'off' setting is ignored)",
      states == [True] * 7, states)
check("Hevanti stays running after the app window closes (the button cannot be turned off)", keeps is True and keeps_off is True, (keeps, keeps_off))
# ---- the quick-start window (F1): when it opens instead of the home screen, and its commands ----
_saved_env = dict(os.environ)
os.environ.pop("BZM_NO_BROWSER", None)
os.environ["BZM_QUICK"] = "1"   # (it is Windows only: this lets the decision be checked on any OS)
_gpu = dict(L.GPU)
_sess = L.APP.session
_mdl = {l: dict(L.MODEL_DL[l]) for l in ("he", "en")}
try:
    L.APP.session = None
    L.GPU["state"] = ""
    L.MODEL_DL["he"].update(state="ready", error="")   # (the model case is checked on its own below)
    L.save_settings(consent_ok=False, quick_start=True, math={})
    r0 = L.quick_start_wanted({"kind": "home"})
    L.save_settings(consent_ok=True)
    r1 = L.quick_start_wanted({"kind": "home"})
    L.save_settings(math={"key": L.keep_secret("AIzaQUICKTEST1234")})
    r2 = L.quick_start_wanted({"kind": "home"})
    r3 = L.quick_start_wanted(None)
    r_file = L.quick_start_wanted({"kind": "offer", "source": "x.mp4"})
    r_rec = L.quick_start_wanted({"kind": "home", "view": "rec"})
    L.GPU["state"] = "failed"
    r_gpu = L.quick_start_wanted({"kind": "home"})
    L.GPU["state"] = "installing"
    r_gpu2 = L.quick_start_wanted({"kind": "home"})
    L.GPU["state"] = ""
    L.APP.session = _FakeSess()
    r_run = L.quick_start_wanted({"kind": "home"})
    L.APP.session = None
    L.save_settings(quick_start=False)
    r_off = L.quick_start_wanted({"kind": "home"})
    L.save_settings(quick_start=True)
    r_model = {}
    for st in ("missing", "failed", "downloading", "ready"):
        L.MODEL_DL["he"]["state"] = st
        r_model[st] = L.quick_start_wanted({"kind": "home"})
    _ck, L.model_check_async = L.model_check_async, lambda: None   # the look at the disk did not answer in time: decided as before
    _w, L.QUICK_MODEL_WAIT_S = L.QUICK_MODEL_WAIT_S, 0.2
    try:
        t0 = time.time()
        while L.MODEL_DL["checking"] and time.time() - t0 < 30:   # (a look started earlier in this test must not answer in the middle)
            time.sleep(0.05)
        L.MODEL_DL["he"]["state"] = "unknown"
        t0 = time.time()
        r_unknown = L.quick_start_wanted({"kind": "home"})
        unknown_took = time.time() - t0
    finally:
        L.model_check_async, L.QUICK_MODEL_WAIT_S = _ck, _w
    L.MODEL_DL["he"]["state"] = "ready"
    os.environ["BZM_NO_BROWSER"] = "1"
    r_nb = L.quick_start_wanted({"kind": "home"})
finally:
    L.APP.session = _sess
    L.GPU.clear(); L.GPU.update(_gpu)
    for l in ("he", "en"):
        L.MODEL_DL[l].clear(); L.MODEL_DL[l].update(_mdl[l])
    os.environ.clear(); os.environ.update(_saved_env)
check("quick start: the first start (no agreement yet) is the home screen", r0[0] is False and "הפעלה ראשונה" in r0[1], r0)
check("quick start: no Gemini key - the home screen", r1[0] is False and "מפתח" in r1[1], r1)
check("quick start: agreed, with a key, nothing running - the quick-start window (also for a second launch with no arguments)", r2 == (True, "") and r3 == (True, ""), (r2, r3))
check("quick start: a file, or the recordings view, was asked for - the home screen", r_file[0] is False and r_rec[0] is False, (r_file, r_rec))
check("quick start: the GPU install failed or is running - the home screen", r_gpu[0] is False and r_gpu2[0] is False, (r_gpu, r_gpu2))
check("quick start: something is running - the home screen", r_run[0] is False and "רץ" in r_run[1], r_run)
check("quick start: the student turned it off - the home screen", r_off[0] is False and "בהגדרות" in r_off[1], r_off)
check("quick start: no browser (a test, a server) - never", r_nb[0] is False, r_nb)
check("quick start: the Hebrew model is missing, failed or still downloading - the home screen (it offers the download)",
      all(r_model[s][0] is False and "מודל העברית" in r_model[s][1] for s in ("missing", "failed", "downloading")) and r_model["ready"] == (True, ""), r_model)
check("quick start: the look at the disk did not answer in time - the quick-start window as before, after a short wait only",
      r_unknown == (True, "") and unknown_took < 2, (r_unknown, unknown_took))
L.save_settings(consent_ok=False, quick_start=True)
L.APP.command({"action": "consent_seen"})
check("quick start: the page tells the tool the student agreed (kept in the settings)", L.load_settings().get("consent_ok") is True)
L.APP.command({"action": "quick_start", "on": False})
check("quick start: the setting is saved and is in what the settings page reads", L.load_settings().get("quick_start") is False and json.loads(get("/api/mirror")[1]).get("quick_start") is False)
L.APP.command({"action": "quick_start", "on": True})
code_q, body_q = get("/quick")
check("quick start: the page is served, with its title (Hevanti first) and the logo for the title bar", code_q == 200 and "<title>הבנתי · חלון התחלה מהירה</title>".encode("utf-8") in body_q and b'rel="icon"' in body_q, code_q)
check("quick start: \"close\" and \"open the app\" are harmless when no window is open (and off Windows)",
      L.APP.command({"action": "quick_close"}).get("ok") is True and L.APP.command({"action": "quick_open_app"}).get("ok") is True)
# "start a new lecture" in the small window: the quick-start window opens on the side (track=False), so closing it never closes Hevanti
_calls = []
_old_open, _old_url = L.open_app_window, L.APP.url
L.open_app_window = lambda url, **kw: (_calls.append((url, kw)), True)[1]
L.APP.url = "http://127.0.0.1:1/"
_old_nb = os.environ.pop("BZM_NO_BROWSER", None)
_r = L.APP.command({"action": "quick_new"})
if _old_nb is not None:
    os.environ["BZM_NO_BROWSER"] = _old_nb
L.open_app_window, L.APP.url = _old_open, _old_url
check("quick start from the small window: opens the quick-start window as a side window (not tracked as the app's window)",
      _r.get("ok") is True and len(_calls) == 1 and _calls[0][0].endswith("/quick") and _calls[0][1].get("track") is False and _calls[0][1].get("size") == L.QUICK_SIZE, (_r, _calls))
# starting a lecture from the app: the app steps aside (minimized, not closed) so only the quick-start window stays; the small window does not ask for it
_calls.clear(); _old_open, _old_url = L.open_app_window, L.APP.url; _old_nb = os.environ.pop("BZM_NO_BROWSER", None)
L.open_app_window = lambda url, **kw: (_calls.append((url, kw)), True)[1]; L.APP.url = "http://127.0.0.1:1/"
_mins = []; _old_th = L.threading.Thread
class _FakeThread:
    def __init__(self, target=None, **k): self.t = target
    def start(self): _mins.append(getattr(self.t, "__name__", ""))
L.threading.Thread = _FakeThread
try:
    L.APP.command({"action": "quick_new", "minimize_app": True}); _a = list(_mins); _mins.clear()
    L.APP.command({"action": "quick_new"}); _b = list(_mins)
finally:
    L.threading.Thread = _old_th; L.open_app_window, L.APP.url = _old_open, _old_url
    if _old_nb is not None: os.environ["BZM_NO_BROWSER"] = _old_nb
check("start a lecture from the app: the quick window opens and then the app is minimized; from the small window it is not", "_minimize_app_then_front_quick" in _a and "_front_quick_window" in _b and "_minimize_app_then_front_quick" not in _b, (_a, _b))
# the floating button must not turn to an X for the window that is being made in the background (it is found before it is marked as waiting: seen opening from the ZIP, 29.11.2026)
class _FakeU:
    def IsWindowVisible(self, h): return True
    def IsIconic(self, h): return False
_old_fm = L._find_mini; L._find_mini = lambda u: 77
try:
    _w0 = L._mini_visible(_FakeU())
    L.MINI_UI["prewarming"] = True
    _w1 = L._mini_visible(_FakeU())
finally:
    L.MINI_UI["prewarming"] = False; L._find_mini = _old_fm
check("the small window counts as open when it is on the screen, but not while it is being made in the background", _w0 is True and _w1 is False, (_w0, _w1))
# "התחלת הרצאה" in the small window, nothing running, the quick-start window already open (maybe minimized on the taskbar): it is brought up, and no second one opens (Windows only: it looks for the real window)
if os.name == "nt":
    _calls.clear(); _old_open, _old_url, _old_fq, _old_u, _old_tm = L.open_app_window, L.APP.url, L._find_quick, L._mini_user32, L.toggle_mini; _old_nb = os.environ.pop("BZM_NO_BROWSER", None)
    L.open_app_window = lambda url, **kw: (_calls.append((url, kw)), True)[1]; L.APP.url = "http://127.0.0.1:1/"
    L._find_quick = lambda u: 4242; L._mini_user32 = lambda: object(); L.toggle_mini = lambda **k: {"ok": True}
    _mins = []; _old_th = L.threading.Thread; L.threading.Thread = _FakeThread
    try:
        _r2 = L.APP.command({"action": "quick_new", "if_closed": True})
    finally:
        L.threading.Thread = _old_th; L.open_app_window, L.APP.url, L._find_quick, L._mini_user32, L.toggle_mini = _old_open, _old_url, _old_fq, _old_u, _old_tm
        if _old_nb is not None: os.environ["BZM_NO_BROWSER"] = _old_nb
    check("'התחלת הרצאה' in the small window with the quick-start window already open (minimized): it is brought to the front, and no second window opens",
          _r2.get("already") is True and "_front_quick_window" in _mins and not _calls, (_r2, _mins, _calls))
check("minimizing the app window never guesses: with no known window it does nothing", L.minimize_app_window() is False)
check("the short-lecture limit is one number on the server (10 s), and the session tells the pages", L.QUICK_STOP_S == 10 and L.Session.__dict__.get("info") is not None and "quick_stop_s" in L.Session("live", "he", None).info() if hasattr(L, "Session") else True)
# ---- a course from the first slide (offered, never applied), and a course chosen while it records ----
import tempfile as _tf
for _c in ("אלגוריתמים", "פיזיקה"):
    L.create_course(_c)


class _Sess2:
    def __init__(self):
        self.stop, self.suggest, self.suggest_off, self.pending_course = threading.Event(), None, False, ""


def _suggestion(slide_text_value, **flags):
    d = _tf.mkdtemp()
    os.makedirs(os.path.join(d, L.SLIDES_NAME))
    open(os.path.join(d, L.SLIDES_NAME, "09-00-00.jpg"), "wb").write(b"x")
    s = _Sess2()
    for k, v in flags.items():
        setattr(s, k, v)
    old = (L.slide_text, L.SUGGEST_POLL_S)
    L.slide_text, L.SUGGEST_POLL_S = (lambda p: slide_text_value), 0.05
    try:
        L.suggest_course_from_slide(s, d, timeout_s=3)
    finally:
        L.slide_text, L.SUGGEST_POLL_S = old
    return s.suggest


sg = _suggestion("אלגוריתמים - הרצאה 3\nסיבוכיות זמן")
check("course from the first slide: a course name on it is offered, with why", sg and sg["course"] == "אלגוריתמים" and sg["why"] == "slide", sg)
check("course from the first slide: a slide with no course name offers nothing", _suggestion("ברוכים הבאים\nמבוא כללי") is None)
check("course from the first slide: nothing is offered after a 'no', or after the student chose", _suggestion("פיזיקה 1", suggest_off=True) is None and _suggestion("פיזיקה 1", pending_course="אלגוריתמים") is None)
check("course from the first slide: two courses on the slide - no guess", _suggestion("אלגוריתמים ופיזיקה") is None)
ls = L.Session("live", "he", "", L.NO_COURSE)
ls.ready = True
_sess_before = L.APP.session
L.APP.session = ls
try:
    r_set = L.APP.command({"action": "set_lecture_course", "course": "פיזיקה"})
    info1, pending1, saved1 = ls.info(), ls.pending_course, L.load_settings().get("course")
    r_same = L.APP.command({"action": "set_lecture_course", "course": L.NO_COURSE})
    info2 = ls.info()
    ls.suggest, ls.suggest_off = {"course": "אלגוריתמים", "why": "slide", "detail": ""}, False
    shown = ls.info()["suggest"]
    r_no = L.APP.command({"action": "suggest_dismiss"})
    hidden = ls.info()["suggest"]
    ls.done = True
    r_done = L.APP.command({"action": "set_lecture_course", "course": "פיזיקה"})
finally:
    L.APP.session = _sess_before
check("course while recording: the chosen course is the one shown, the lecture is marked as moving, and the course is remembered for next time",
      r_set["ok"] and pending1 == "פיזיקה" and info1["course"] == "פיזיקה" and info1["moving"] is True and info1["course_now"] == L.NO_COURSE and saved1 == "פיזיקה", (r_set, info1, saved1))
check("course while recording: choosing the course it is already in cancels the move", r_same["ok"] and info2["moving"] is False and info2["course"] == L.NO_COURSE, info2)
check("course while recording: a course offered is in the session info until the student says no", shown and shown["course"] == "אלגוריתמים" and hidden is None and r_no["ok"], (shown, hidden))
check("course while recording: no lecture running - refused in words", r_done["ok"] is False and "אין עכשיו" in r_done["error"], r_done)
# ---- a recording with no course (30.11.2026): the first slide's course is offered too, and taking it moves the recording when it is closed ----
rs = L.Session("rec", "he", "", L.NO_COURSE)
rs.ready = True
L.APP.session = rs
try:
    r_rec = L.APP.command({"action": "set_lecture_course", "course": "פיזיקה"})
    r_rec_no = L.APP.command({"action": "suggest_dismiss"})
finally:
    L.APP.session = _sess_before
check("recording: the course offered can be taken (it is marked as moving)", r_rec["ok"] and rs.pending_course == "פיזיקה" and rs.info()["moving"] is True, (r_rec, rs.info()))
check("recording: 'no' to the offer works too", r_rec_no["ok"] and rs.suggest_off is True, r_rec_no)


def _rec_folder(name):
    d = os.path.join(L.course_dir(L.NO_COURSE), name)
    os.makedirs(os.path.join(d, L.SLIDES_NAME), exist_ok=True)
    open(L.lecture_txt(d), "w", encoding="utf-8").write("[09:00:00 | +0:00:01] שלום\n")
    return d


_rd = _rec_folder("הקלטה לבדיקה")
mv = L.Session("rec", "he", "", L.NO_COURSE)
mv.rec_dir, mv.pending_course = L.lib_rel(_rd), "פיזיקה"
L.APP._run(mv, lambda s: None)   # (the session is over: App._run moves it)
_moved = os.path.join(L.course_dir("פיזיקה"), "הקלטה לבדיקה")
check("recording: closed after the course was taken - its folder moved to that course, with its transcript", not os.path.exists(_rd) and os.path.isfile(L.lecture_txt(_moved)) and mv.course == "פיזיקה", (os.path.exists(_rd), os.listdir(L.course_dir("פיזיקה"))))
_rd2 = _rec_folder("הקלטה שנשארת")
st2 = L.Session("rec", "he", "", L.NO_COURSE)
st2.rec_dir = L.lib_rel(_rd2)
L.APP._run(st2, lambda s: None)
check("recording: closed with no course taken - it stays where it was", os.path.isfile(L.lecture_txt(_rd2)))
gone = L.Session("rec", "he", "", L.NO_COURSE)
gone.rec_dir, gone.pending_course = L.NO_COURSE + "/אין כזו", "פיזיקה"
L.APP._run(gone, lambda s: None)
check("recording: a folder that is not there - nothing breaks, it is said in the black window", gone.done and gone.course == L.NO_COURSE)
import inspect  # noqa: E402
_src = inspect.getsource(L.run_recording)
check("recording: the first slide is read for a course only when it has no course and has video", "suggest_course_from_slide" in _src and "rec.course == NO_COURSE and media.video is not None" in _src)
check("recording: before it moves, the transcription and the slides in the background are waited for (at most REC_MOVE_WAIT_S), else it stays",
      "t.join(REC_MOVE_WAIT_S)" in _src and 'sess.pending_course = ""' in _src and L.REC_MOVE_WAIT_S >= 30)
# ---- F3/F4: the quick window's place, its own profile, the saved card, "open the lecture" ----
check("quick window: centred in the work area (also when the area starts away from 0,0)", L._center_xy((0, 0, 1920, 1040), 380, 440) == (770, 300) and L._center_xy((-1920, 0, 0, 1040), 380, 440) == (-1150, 300) and L._center_xy((0, 0, 300, 300), 380, 440) == (0, 0))
check("quick window: its size is small (380 x 520) and it has a browser profile of its own, in the local folder", L.QUICK_SIZE == (380, 520) and os.path.dirname(L.quick_profile_dir()) == L.LOCAL_DIR and L.quick_profile_dir() != L.mini_profile_dir())
im_c, wc_, hc_ = L._toast_image("ההרצאה נשמרה", 1.0, False, "check")
chip_c = tuple(im_c.getpixel((wc_ - 17, 22))[:3])
chip_cd = tuple(L._toast_image("ההרצאה נשמרה", 1.0, True, "check")[0].getpixel((wc_ - 17, 22))[:3])
check("saved card above the floating button: a Green Soft chip (never yellow), light and night, and a card wide enough for the words", chip_c == (220, 235, 223) and chip_cd == (37, 56, 43) and wc_ > 150, (chip_c, chip_cd, wc_))
check("open the lecture: a lecture that is not there is refused in words", L.APP.command({"action": "open_lecture", "f": "אין/כזו"}).get("ok") is False)
_lec = os.path.join(L.course_dir("אלגוריתמים"), "הרצאה לפתיחה")
os.makedirs(_lec, exist_ok=True)
open(os.path.join(_lec, "הרצאה לפתיחה.txt"), "w", encoding="utf-8").write("# x\n")
check("open the lecture: a lecture that is there is accepted (the window itself opens only on Windows)", L.APP.command({"action": "open_lecture", "f": "אלגוריתמים/הרצאה לפתיחה"}).get("ok") is True)
check("open the settings (the key button of the small window): accepted; the window itself opens only on Windows", L.APP.command({"action": "open_settings"}).get("ok") is True)
_ss = L.Session("live", "he", "", L.NO_COURSE)
_ss.saved = {"course": "פיזיקה", "minutes": 46, "slides": 9, "f": "פיזיקה/x"}
check("saved: the session info carries what was saved (course, minutes, slides, the lecture)", _ss.info()["saved"] == {"course": "פיזיקה", "minutes": 46, "slides": 9, "f": "פיזיקה/x"} and L.Session("live", "he").info()["saved"] is None)
check("saved: the count the floating button watches is in /api/app", "saved_n" in json.loads(get("/api/app")[1]))
# ---- the floating button: its picture (logo, X, red dot), the animation's curve and shapes, and where the window opens ----
def _near(im, x, y, pred):
    return any(pred(im.getpixel((xx, yy))) for xx in range(x - 1, x + 2) for yy in range(y - 1, y + 2))


_is_green = lambda c: abs(c[0] - 27) < 12 and abs(c[1] - 110) < 12 and abs(c[2] - 75) < 12 and c[3] == 255
_is_yellow = lambda c: c[0] > 225 and c[1] > 185 and c[2] < 120 and c[3] == 255
_is_cream = lambda c: c[0] > 215 and c[1] > 210 and c[2] > 190 and c[3] == 255
_is_white = lambda c: c[0] > 235 and c[1] > 235 and c[2] > 235 and c[3] == 255
_is_red = lambda c: abs(c[0] - 194) < 14 and abs(c[1] - 65) < 14 and abs(c[2] - 45) < 14 and c[3] == 255
b_logo = L._button_image(56, 0.0, False)
b_dot = L._button_image(56, 0.0, True, "right")
b_x = L._button_image(56, 1.0, True, "right")
b_left = L._button_image(56, 0.0, True, "left")
b_mid = L._button_image(56, 0.5, True, "right")
check("floating button: the circle is solid green (1B6E4B) with nothing round it, and the corners are see-through", _is_green(b_logo.getpixel((5, 28))) and _is_green(b_logo.getpixel((50, 28))) and b_logo.getpixel((0, 0))[3] == 0 and b_logo.getpixel((55, 55))[3] == 0 and b_logo.getpixel((28, 0))[3] > 150, [b_logo.getpixel(q) for q in ((5, 28), (0, 0), (28, 0))])
check("floating button: the logo is a thin cream line (no cream disc, no fill) with the cream letter ה inside, its left leg soft green, and no yellow", _near(b_logo, 12, 25, _is_cream) and _near(b_logo, 28, 20, _is_cream) and _near(b_logo, 33, 26, _is_cream) and _near(b_logo, 23, 28, lambda c: abs(c[0] - 220) < 14 and abs(c[1] - 235) < 14 and c[3] == 255) and not any(_is_yellow(b_logo.getpixel((x, y))) for x in range(56) for y in range(56)) and _is_green(b_logo.getpixel((18, 34))) and not _near(b_logo, 28, 28, _is_cream), [b_logo.getpixel(q) for q in ((12, 25), (28, 20), (33, 26), (23, 28))])
check("floating button: open, the logo is gone and a white X is in its place (no yellow, no cream)", _near(b_x, 28, 28, _is_white) and _near(b_x, 20, 20, _is_white) and _near(b_x, 36, 20, _is_white) and not any(_is_yellow(b_x.getpixel((x, y))) for x in range(56) for y in range(56)) and not _near(b_x, 12, 25, _is_cream), [b_x.getpixel(q) for q in ((28, 28), (20, 20), (36, 20))])
check("floating button: the red dot (C2412D) is at the bottom, on the side of the screen's edge (not at the top, where it read as an unread badge), and not when nothing is recorded", _near(b_dot, 45, 45, _is_red) and not _near(b_dot, 11, 45, _is_red) and not _near(b_dot, 45, 11, _is_red) and _near(b_left, 11, 45, _is_red) and not _near(b_left, 45, 45, _is_red) and not _near(b_logo, 45, 45, _is_red) and _near(b_x, 45, 45, _is_red))
check("floating button: the red dot is 11 across on a button of 56 (radius 5.5): red 4 px from its centre, the ring (not red) 7 px away", _is_red(b_dot.getpixel((48, 45))) and not _is_red(b_dot.getpixel((51, 45))), [b_dot.getpixel(q) for q in ((48, 45), (51, 45))])
import tempfile as _tf
from PIL import Image
_ico = os.path.join(_tf.mkdtemp(), "w.ico")
L._write_window_icon(_ico)
_ic = Image.open(_ico)
_isz = sorted(_ic.info.get("sizes", []))
check("window icon: a .ico of 7 sizes (16 to 256), the logo is a green bubble with a white letter ה and a soft left leg, a thin light outline, no yellow", _isz == [(n, n) for n in (16, 24, 32, 48, 64, 128, 256)] and (lambda f: _is_white(f.getpixel((128, 67))) and _is_white(f.getpixel((169, 103))) and abs(f.getpixel((87, 130))[0] - 220) < 14 and _is_cream(f.getpixel((128, 7))) and abs(f.getpixel((60, 100))[1] - 122) < 12 and not any(_is_yellow(f.getpixel((x, y))) for x in range(0, 256, 3) for y in range(0, 256, 3)))(_ic.ico.getimage((256, 256)).convert("RGBA")), _isz)
b_play, b_play_n = L._button_image(56, 0.0, "play", "right"), L._button_image(56, 0.0, "play", "right", True)
_is_black = lambda c: c[0] < 60 and c[1] < 60 and c[2] < 60 and c[3] > 230
check("floating button, a recording in the player: a white disc with a green play triangle in a black ring where the red dot is, no red, the same at night (10.12.2026)",
      all(_near(b, 45, 45, _is_green) and _is_white(b.getpixel((40, 45))) and _is_black(b.getpixel((52, 45))) and not _near(b, 45, 45, _is_red) for b in (b_play, b_play_n)),
      [b_play.getpixel(q) for q in ((45, 45), (40, 45), (52, 45))])
check("floating button, play: on the left side of the screen it moves to the left corner", _is_black(L._button_image(56, 0.0, "play", "left").getpixel((3, 45)))
      or _is_white(L._button_image(56, 0.0, "play", "left").getpixel((8, 45))), L._button_image(56, 0.0, "play", "left").getpixel((8, 45)))
ring_light, ring_night = L._button_image(56, 0.0, True, "right", False).getpixel((51, 45)), L._button_image(56, 0.0, True, "right", True).getpixel((51, 45))
# (the ring is 1.6 px wide and drawn exactly since 14.12.2026: this pixel is 90% inside it)
check("floating button: the ring round the dot is the colour of the page (paper by day, night paper at night)", ring_light[0] > 235 and ring_light[2] > 220 and ring_light[3] > 200 and ring_night[0] < 60 and ring_night[3] > 200, (ring_light, ring_night))
check("floating button: a moment of the turn is neither the logo nor the X", b_mid.tobytes() != b_logo.tobytes() and b_mid.tobytes() != b_x.tobytes())
check("floating button: it is drawn the same at 125% and 150% (a bigger picture, the same shape: green, the dot, the X)", all(_is_green(L._button_image(S_, 0.0, False).getpixel((int(S_ * 5 / 56), S_ // 2))) and _near(L._button_image(S_, 1.0, False), S_ // 2, S_ // 2, _is_white) and _near(L._button_image(S_, 0.0, True, "right"), int(S_ * 0.8), int(S_ * 0.8), _is_red) for S_ in (70, 84)))
check("floating button: the bytes for Windows are premultiplied BGRA, S x S x 4", len(L._button_rgba(56, 0.0, True)) == 56 * 56 * 4 and L._button_rgba(56, 0.0, True)[3] == 0)
# the beat of the red dot is smooth (14.12.2026: Pillow's ellipse snapped to whole pixels, so 24 frames of a beat held only 5-8 pictures)
for S_ in (56, 70):
    beat = [L._button_image(S_, 0.0, True, "right", dot_scale=round(L._rec_dot_scale(i * L.REC_BEAT_MS / 1000.0), 4)) for i in range(72)]
    shown = len({b.tobytes() for b in beat})
    check("floating button %d: every frame of the dot's beat is its own picture (no jumps between held frames)" % S_, shown >= 60, shown)
    import numpy as _np
    seen = [_np.frombuffer(L._premultiplied_bgra(b_), _np.uint8).astype(_np.int16) for b_ in beat]   # (what Windows gets: premultiplied, so a see-through pixel has no colour)
    steps = [int(_np.abs(a - b).max()) for a, b in zip(seen, seen[1:])]
    check("floating button %d: from one frame of the beat to the next, no pixel jumps (each moves a little)" % S_, max(steps) <= 40, max(steps))
check("floating button: the beat is gentle, the dot is 0.93-1.07 of its size", all(0.929 <= L._rec_dot_scale(t / 10.0) <= 1.071 for t in range(48)))
check("floating button: the dot still has its exact colour in the middle", L._button_image(56, 0.0, True, "right").getpixel((45, 45))[:3] == L.BTN_REC)
# the hovered button: a halo round the circle, in a window a little bigger than the circle (the circle stays where it was)
for S_ in (56, 70, 84):
    P_ = int(round(9 * S_ / 56))
    rest, hov = L._button_image(S_, 0.0, False, pad=P_), L._button_image(S_, 0.0, False, pad=P_, hover=1.0)
    plain = L._button_image(S_, 0.0, False)
    c_ = S_ // 2 + P_
    check(f"hover halo at {S_}: the picture is S + 2*pad wide, the circle in its middle is the same picture, hovered or not",
          rest.size == hov.size == (S_ + 2 * P_, S_ + 2 * P_) and rest.crop((P_ + S_ // 4, P_ + S_ // 4, P_ + 3 * S_ // 4, P_ + 3 * S_ // 4)).tobytes() == hov.crop((P_ + S_ // 4, P_ + S_ // 4, P_ + 3 * S_ // 4, P_ + 3 * S_ // 4)).tobytes() == plain.crop((S_ // 4, S_ // 4, 3 * S_ // 4, 3 * S_ // 4)).tobytes())
    check(f"hover halo at {S_}: at rest the edge is see-through; hovered there is a glow just outside the circle that fades out, and the corners stay see-through",
          rest.getpixel((c_, 1))[3] == 0 and hov.getpixel((c_, P_ - 1))[3] > 60 and hov.getpixel((c_, P_ - 1))[3] > hov.getpixel((c_, 1))[3] > 0
          and hov.getpixel((0, 0))[3] == 0 and hov.getpixel((hov.width - 1, hov.height - 1))[3] == 0)
    check(f"hover halo at {S_}: the glow is green and the ring at the edge is the soft green",
          _is_green(hov.getpixel((c_, P_ - 1))[:3]) or (hov.getpixel((c_, P_ - 1))[1] > hov.getpixel((c_, P_ - 1))[0]), hov.getpixel((c_, P_ - 1)))
mid_h = L._button_image(56, 0.0, False, pad=9, hover=0.5)
check("hover halo: halfway in is between none and full (it fades in)", L._button_image(56, 0.0, False, pad=9).getpixel((37, 8))[3] < mid_h.getpixel((37, 8))[3] < L._button_image(56, 0.0, False, pad=9, hover=1.0).getpixel((37, 8))[3])
check("hover halo: the bytes for Windows are premultiplied BGRA, W x W x 4", len(L._button_rgba(56, 0.0, True, "right", False, 1.0, 9, 1.0)) == 74 * 74 * 4)
# the shadow under the button (9.12.2026): its own click-through window, S + 2*SP wide, black, darker below the circle than above it
for S_, SP_ in ((56, 14), (70, 18), (84, 21)):
    sh = L._button_shadow(S_, SP_)
    W_ = S_ + 2 * SP_
    c_ = W_ // 2
    below, above, side_ = sh.getpixel((c_, SP_ + S_ + 2))[3], sh.getpixel((c_, SP_ - 2))[3], sh.getpixel((SP_ - 2, c_))[3]
    check(f"button shadow at {S_}: S + 2*SP wide, black, a soft shadow just under the circle that is darker than above it, and see-through at the far edges",
          sh.size == (W_, W_) and max(sh.getpixel((c_, c_))[:3]) == 0 and below > 40 and below > above and side_ > 0
          and sh.getpixel((0, 0))[3] == 0 and sh.getpixel((0, c_))[3] < 4 and sh.getpixel((W_ - 1, c_))[3] < 4,
          (sh.size, below, above, side_, sh.getpixel((0, c_))[3]))
check("button shadow: the two layers are laid with alpha-over (a + b(1 - a))", L._alpha_over(Image.new("L", (1, 1), 128), Image.new("L", (1, 1), 128)).getpixel((0, 0)) == 192)
check("button shadow: kept (the same picture object the second time)", L._button_shadow(56, 14) is L._button_shadow(56, 14))
ease = [L._bezier_ease(k / 20.0) for k in range(21)]
check("animation: the easing curve cubic-bezier(0.2, 0.8, 0.2, 1) starts at 0, ends at 1, never goes back, and starts fast", ease[0] == 0.0 and ease[-1] == 1.0 and all(b >= a for a, b in zip(ease, ease[1:])) and ease[2] > 0.3 and ease[10] > 0.9, ease)
shut = [L._close_size(k / 10.0) for k in range(11)]
steps = [a - b for a, b in zip(shut, shut[1:])]
check("animation: closing starts to shrink at once and no frame jumps more than a quarter of the window (it fell into the button in its last frames, 8.12.2026)",
      shut[0] == 1.0 and shut[-1] == 0.0 and all(s >= 0 for s in steps) and shut[2] < 0.95 and max(steps) <= 0.25 and shut[8] < 0.1, shut)
g0, g1 = L._glyph_params(0.0), L._glyph_params(1.0)
check("animation: the logo turns a quarter, shrinks to 0.6 and fades out while the X turns in, grows from 0.6 to 1 and fades in",
      g0["logo"] == (0.0, 1.0, 1.0) and g0["x"][2] == 0.0 and g1["logo"][2] == 0.0 and g1["logo"][0] == -90.0 and abs(g1["logo"][1] - 0.6) < 1e-9 and g1["x"] == (0.0, 1.0, 1.0) and abs(g0["x"][1] - 0.6) < 1e-9 and g0["x"][0] == 90.0, (g0, g1))
check("animation: the window grows from the point nearest the button - nothing at the start, all of it at the end, always inside the window",
      L._grow_rect(0.0, 380, 460, 190, 460) == (190, 460, 190, 460) and L._grow_rect(1.0, 380, 460, 190, 460) == (0, 0, 380, 460) and L._grow_rect(0.5, 380, 460, 190, 460) == (95, 230, 285, 460)
      and L._grow_rect(0.0, 380, 460, -50, 900) == (0, 460, 0, 460) and all(0 <= v for v in L._grow_rect(0.3, 380, 460, 380, 0)))
AREA = (0, 0, 1920, 1040)
pos = {c: L._mini_xy_above(AREA, c, 56, 12, 380, 460, 8) for c in ("br", "bl", "tr", "tl")}
check("window place: above the button for the two bottom corners, with 8 pixels between (the button stays where it is)", pos["br"] == (1528, 440) and pos["bl"] == (12, 440) and pos["br"][1] + 460 + 8 == 908 == L._mini_btn_xy(type("A", (), {"left": 0, "top": 0, "right": 1920, "bottom": 1040}), "br", 56, 12)[1], pos)
check("window place: below the button for the two top corners, on the same side", pos["tr"] == (1528, 140) and pos["tl"] == (12, 140) and pos["tr"][1] == 76 + 56 + 8, pos)
check("window place: always inside the work area (a low screen, a second screen to the left, 150% scaling)",
      L._mini_xy_above((0, 0, 800, 400), "br", 56, 12, 380, 460, 8)[1] == 0 and L._mini_xy_above((-1920, 0, 0, 1040), "bl", 56, 12, 380, 460, 8)[0] == -1908
      and all(0 <= x <= 1920 - 570 and 0 <= y <= 1040 - 690 for x, y in (L._mini_xy_above(AREA, c, 84, 18, 570, 690, 12) for c in ("br", "bl", "tr", "tl"))))
_before_find = L._find_mini
L._find_mini = lambda u: (_ for _ in ()).throw(AssertionError("the button must not look at the small window to decide to stay"))
L.APP.session = _FakeSess()
try:
    L.save_settings(mini_button=True)
    stays = L.mini_button_wanted()
finally:
    L._find_mini = _before_find
    L.APP.session = _sess_before
check("floating button: it stays while the small window is open (the decision does not look at the window)", stays is True)
_real_anim = L._windows_animations_on
L._windows_animations_on = lambda: True   # (a build machine has Windows animations off: this checks the app's choice alone)
L.save_settings(a11y_still=False)
m_on = L._motion_allowed()
L.APP.command({"action": "a11y_still", "on": True})
m_off = L._motion_allowed()
L.APP.command({"action": "a11y_still", "on": False})
m_back = L._motion_allowed()
L._windows_animations_on = lambda: False
m_win_off = L._motion_allowed()
L._windows_animations_on = _real_anim
check("animation: motion is allowed, unless the student chose no animations and motion in the app (the app tells the tool), or Windows has its animations off",
      m_on is True and m_off is False and m_back is True and m_win_off is False, (m_on, m_off, m_back, m_win_off))
check("a command without the page's header is refused (another site cannot drive Hevanti)", refused)

# ---- the app's tab/window was closed (real Windows run, 12.11.2026: it quit 8 s later although the floating button was on) ----
import time as _t
_wait0, _btn0 = L.TAB_CLOSED_WAIT_S, L._button_keeps_running
L.TAB_CLOSED_WAIT_S = 0.2
L.APP.quit_evt.clear()
L._button_keeps_running = lambda: True
L.APP.command({"action": "tab_closed"})
_t.sleep(0.8)
kept = not L.APP.quit_evt.is_set()
L._button_keeps_running = lambda: False
L.APP.command({"action": "tab_closed"})
_t.sleep(0.8)
quit_without = L.APP.quit_evt.is_set()
L.APP.quit_evt.clear()
L.TAB_CLOSED_WAIT_S, L._button_keeps_running = _wait0, _btn0
check("the app's tab is closed: Hevanti stays while the floating button is on, and closes when it is off", kept and quit_without, (kept, quit_without))

# ---- the quick-start window opened from the small window comes to the front (a real Windows run: it opened behind the keyboard focus, Esc did nothing) ----
if os.name == "nt":
    _fq, _bf, _u = L._find_quick, L._bring_front, L._mini_user32
    _calls = []
    L._find_quick = lambda u: 4242
    L._bring_front = lambda u, h: _calls.append(h)
    L._mini_user32 = lambda: object()
    L._front_quick_window()
    L._find_quick, L._bring_front, L._mini_user32 = _fq, _bf, _u
    check("the quick-start window opened from the small window is brought to the front", _calls == [4242], _calls)

# audit 12.11.2026, phase A
_src = _parts.source()
check("two links with one title get two files; the #fragment does not count",
      L.url_tag("https://x/a?id=1") != L.url_tag("https://x/a?id=2") and L.url_tag("https://x/a#t=5") == L.url_tag("https://x/a"))
check("the silence filter is turned off only for an error about the filter itself",
      L._vad_problem(ImportError("x")) and L._vad_problem(Exception("onnxruntime failed")) and not L._vad_problem(RuntimeError("CUDA out of memory")))
class _BadModel:
    def transcribe(self, *a, **k):
        raise RuntimeError("CUDA out of memory")
L.USE_VAD = True
try:
    L.transcribe(_BadModel(), 1, [0.0] * 16000, "")
    _raised = False
except RuntimeError:
    _raised = True
check("a transient error in one piece does not turn the silence filter off for good", _raised and L.USE_VAD is True)
check("the sound watchdog reconnects only when nothing waits in the queue (a slow piece must not throw the queue away)",
      'now - last_audio > 8 and now - last_reconnect > 15 and q.qsize() == 0' in _src and 'now - last_audio > 45 and now - last_reconnect > 45 and q.qsize() == 0' in _src)
check("a piece that cannot be transcribed is skipped, the lecture goes on", "def _handle_chunk(" in _src and 'save_error("live chunk")' in _src)
_ask = open(os.path.join(L.SCRIPT_DIR, "ask.js"), encoding="utf-8").read()
_mini = open(os.path.join(L.SCRIPT_DIR, "mini.html"), encoding="utf-8").read()
check("a new lecture starts a new conversation in the small window (no old answers in 'more details')", "reset: resetChat" in _ask and "box.reset()" in _mini)
_ah = _ask[_ask.index("async function askHere"):]
_ah = _ah[:_ah.index("here.addEventListener")]
check("a failed question asked again leaves one error, not two (no-GPU laptop test 17.12.2026)",
      'conv.querySelectorAll(".qa.err")' in _ah and _ah.index('querySelectorAll(".qa.err")') < _ah.index('conv.appendChild(qa)'))
check("no 'עוד פרטים' / 'תן דוגמה' under a failure, back on the next question",
      "follow2.hidden = true" in _ah[_ah.index('qa.classList.add("err")'):] and "follow2.hidden = false" in _ah[:_ah.index('conv.appendChild(qa)')])

# third-party notices (audit 12.11.2026): the file, the full texts, the written offer for the GPL libraries, the visible credit
_sys = os.path.dirname(L.SCRIPT_DIR)
_tp = open(os.path.join(_sys, "THIRD-PARTY-NOTICES.txt"), encoding="utf-8").read()
check("third-party notices: FFmpeg/PyAV with the GPL and LGPL texts, source links and a written offer",
      all(w in _tp for w in ("GPL-2.0.txt", "LGPL-2.1.txt", "ffmpeg.org", "pyav-ffmpeg", "Written offer", "libx264")) and
      all(os.path.isfile(os.path.join(_sys, "licenses", n)) for n in ("GPL-2.0.txt", "LGPL-2.1.txt", "Apache-2.0.txt", "CC-BY-4.0.txt")))
check("third-party notices: the ivrit.ai models with their licenses and credit, the CC BY video, Tesseract, KaTeX",
      all(w in _tp for w in ("ivrit-ai/whisper-large-v3-turbo-ct2", "Apache License 2.0", "Yakov Kolani", "CC-BY-4.0", "Dvir Ross", "Tesseract", "KaTeX")))
_lic = open(os.path.join(_sys, "LICENSE.txt"), encoding="utf-8").read()
_appsrc = open(os.path.join(L.SCRIPT_DIR, "app.html"), encoding="utf-8").read()
check("the license and the app point to the notices, and the app credits ivrit.ai", "THIRD-PARTY-NOTICES.txt" in _lic and "ivrit.ai" in _appsrc and "Yakov Kolani" in _appsrc)

# audit #8, #9: AI windows are told by a whole part of the title; one failure of the painting over does not turn it off
_cases = [("Claude", True), ("Claude Shannon - Wikipedia", False), ("שאלה על אינטגרל - Claude", True), ("ChatGPT", True),
          ("ChatGPT and 2 more pages - Personal - Microsoft Edge", True), ("ChatGPT ועוד 2 דפים - אישי - Microsoft Edge", True),
          ("Google Gemini", True), ("Gemini protocol.pdf", False), ("Microsoft Copilot", True), ("Perplexity", True),
          ("‫הבנתי‬", True), ("הבנתי · האפליקציה", True), ("הרצאה 3 - YouTube", False), ("ChatGPT Plus pricing - Google Search", False)]
_bad = [t for t, want in _cases if L.mask_title(t) != want]
check("AI and Hevanti windows are found by a whole part of the title (a lecture about Claude Shannon is not greyed out)", not _bad, _bad)


def _greyed(*wins):   # the made-up windows (title, program, rectangle), the top one first: is the point (150, 150) painted?
    pic = L.np.zeros((400, 600, 4), L.np.uint8)
    L.mask_windows(pic, {"left": 0, "top": 0, "width": 600, "height": 400}, list(wins))
    return bool(pic[150, 150, 0])


_ai, _lec = (100, 100, 200, 200), (0, 0, 600, 400)
check("the AI's program is painted grey whatever its title is (claude.exe)", _greyed(("שיחה חדשה", "claude.exe", _ai), ("הרצאה 3", "zoom.exe", _lec))
      and _greyed(("New chat", "ChatGPT.exe", _ai)) and not _greyed(("שיחה חדשה", "notepad.exe", _ai)))
check("an AI window behind the lecture does not paint the lecture, and one in front of it is painted", not _greyed(("הרצאה 3", "zoom.exe", _lec), ("Claude", "claude.exe", _ai))
      and _greyed(("Claude", "claude.exe", _ai), ("הרצאה 3", "zoom.exe", _lec)))

# what is said and what is logged (27.12.2026): show() and the progress line reach the page of the App that is there now, and the log knows the version
class _Page:
    def __init__(self):
        self.said, self.progress = [], []

    def add_note(self, text):
        self.said.append(text)

    def set_progress(self, text):
        self.progress.append(text)


_app, _elog, _out = L.APP, L.ERROR_LOG, sys.stdout
try:
    L.ERROR_LOG, sys.stdout = os.path.join(TMP, "said_errors.txt"), io.StringIO()
    L.show("הודעה לדף")
    _real = [n["text"] for n in L.APP.notes][-1:]
    L.show_status("סיימתי 12%")
    _line = L.APP.progress
    L.APP.set_progress("")
    L.APP = _Page()
    L.show("עוד הודעה")
    L.log("עם שעה")
    L.show("=" * 20)
    L.show_status("סיימתי 13%")
    _new = L.APP
    del L.APP
    L.show("לפני שהדף קיים")
    L.show_status("עוד לפני")
    _black = sys.stdout.getvalue()
    try:
        raise ValueError("https://example.com/a?token=SECRET")
    except ValueError:
        L.save_error("בדיקת היומן")
        L.note_error("בדיקת היומן בקצרה")
    with open(L.ERROR_LOG, encoding="utf-8") as _f:
        _logged = _f.read()
finally:
    L.APP, L.ERROR_LOG, sys.stdout = _app, _elog, _out
check("a message and the progress line reach the page", _real == ["הודעה לדף"] and _line == "סיימתי 12%", (_real, _line))
check("...of the App that is there now, and a line of === is not a message", _new.said[0] == "עוד הודעה" and len(_new.said) == 2 and _new.said[1].endswith("] עם שעה")
      and _new.progress == ["סיימתי 13%"], (_new.said, _new.progress))
check("...and before there is an App a message only goes to the black window", L.visual_rtl("לפני שהדף קיים") in _black or "לפני שהדף קיים" in _black, _black[-200:])
check("the log says the version and the place, with no query string of a link", f"(גרסה {L.VERSION}) בדיקת היומן ---" in _logged and f"(גרסה {L.VERSION}) בדיקת היומן בקצרה ---" in _logged
      and "Traceback" in _logged and "ValueError (<module>:" in _logged and "SECRET" not in _logged, _logged)
# is there an App, and what is running in it (31.12.2026): asked by code that also runs before the App is made, or with none (a download from the installer)
_app, _out, _lines = L.APP, sys.stdout, io.StringIO()
_job = lambda **k: type("Session", (), k)()
_had = _app.session, _app.progress
_ocr = []   # (the text of old slides is read only while nothing runs)
import hevanti_base  # noqa: E402
_seen, _other = [hevanti_base.current_app() is _app], object()
try:
    sys.stdout = _lines
    _app.session = _job(done=False)
    _runs = [L.session_running()]
    _ocr.append(L.OcrWorker.busy(None))
    _app.session = _job(done=True)
    _runs.append(L.session_running())
    _ocr.append(L.OcrWorker.busy(None))
    _app.session = None
    _runs.append(L.session_running())
    L._progress_line("מוריד 5%")
    _line = _app.progress
    L.APP = _other
    _seen.append(hevanti_base.current_app() is _other)
    del L.APP
    _seen.append(hevanti_base.current_app() is None)
    _runs.append(L.session_running())
    _ocr.append(L.OcrWorker.busy(None))
    L._progress_line("מוריד 6%")
    L.APP = None
    _runs.append(L.session_running())
finally:
    L.APP, sys.stdout = _app, _out
    _app.session = _had[0]
    _app.set_progress(_had[1])
check("a part reaches the App of this moment, and None while there is none", _seen == [True, True, True], _seen)
check("a lecture is running only while its session is, and never when there is no App", _runs == [True, False, False, False, False], _runs)
check("...the text of old slides waits for the lecture to end, and only for that", _ocr == [True, False, False], _ocr)
check("a download's line reaches the page, and before there is an App only the black window", _line == "מוריד 5%" and _app.progress != "מוריד 6%" and all(x in _lines.getvalue() or L.visual_rtl(x) in _lines.getvalue()
      for x in ("מוריד 5%", "מוריד 6%")), (_line, _lines.getvalue()[-200:]))
_prog = os.path.dirname(os.path.abspath(L.__file__))
check("the program's folders are worked out from where its files are", (L.SCRIPT_DIR, L.SYSTEM_DIR, L.HERE) == (_prog, os.path.dirname(_prog), os.path.dirname(os.path.dirname(_prog)))
      and L.STUCK_LOG == os.path.join(L.SYSTEM_DIR, "loading_stuck.txt"), (L.SCRIPT_DIR, L.SYSTEM_DIR, L.HERE, L.STUCK_LOG))
check("one failure of painting over the AI windows skips that picture, it stops only after 5 in a row and says so",
      "self.mask_fails >= 5" in _src and 'save_error("mask windows")' in _src)
check("the sound watchdog's clocks are monotonic (a clock change does not blind it)", "now = time.monotonic()" in _src and "last_audio = time.monotonic()" in _src)
# 12.11.2026: closing from the small window closes every window; the quick-start window keeps its size; no "saved" card after a delete
_src = _parts.source()
_cw = _src[_src.index("def close_our_windows"):_src.index("def open_start_window")]
check("closing Hevanti closes the quick-start window and every other Hevanti window too", "_find_quick(u)" in _cw and "QUICK_TITLE" in _cw and "PAGE_TITLE" in _cw)
_ks = L._profile_kill_script([os.path.join("C:/x", "quick-profile"), os.path.join("C:/x", "it's-profile")])
check("closing Hevanti also force-stops the browsers of the quick-start and floating windows by their profile folder",
      "_kill_profile_browsers()" in _cw and "quick-profile" in _ks and "it''s-profile" in _ks and "Stop-Process" in _ks and "msedge.exe" in _ks and "Start-Sleep" in _ks
      and "quick_profile_dir()" in _src[_src.index("def _kill_profile_browsers"):_src.index("def open_start_window")]
      and "mini_profile_dir()" in _src[_src.index("def _kill_profile_browsers"):_src.index("def open_start_window")])
_q = open(os.path.join(L.SCRIPT_DIR, "quick.html"), encoding="utf-8").read()
check("quick window: a new course's name box takes the place of the list (no growing, no scroll bar)",
      '$("#course").hidden = true; $("#newc").hidden = false' in _q and '$("#newc").hidden = true; $("#course").hidden = false' in _q)
_radii = [dict(__import__("re").findall(r"(--r-(?:control|small|axis)):([0-9a-z]+);", open(os.path.join(L.SCRIPT_DIR, f + ".html"), encoding="utf-8").read())) for f in ("app", "player", "quick")]
check("corners: the same names and values in the app, the player and the quick-start window", _radii == [{"--r-control": "12px", "--r-small": "8px", "--r-axis": "0px"}] * 3, _radii)
check("quick window: the title is one even weight of the body font", __import__("re").search(r"\.top\{[^}]*font-family:var\(--f-body\);[^}]*font-weight:800", _q))
_m = open(os.path.join(L.SCRIPT_DIR, "mini.html"), encoding="utf-8").read()
check("small window: after stop and delete no saved card is drawn", "!discardedHere ? s.saved : null" in _m)
check("a lecture starting prepares the small window in the background", "prewarm_mini" in _src[_src.index("    def start(self, kind, lang, fn"):_src.index("    def _run(self, sess, fn")])

# audit phase B (12.11.2026)
import hashlib as _hl, tempfile as _tf, shutil as _sh
_ROOT = os.path.dirname(os.path.dirname(L.SCRIPT_DIR))
_txt = lambda *p: open(os.path.join(_ROOT, *p), encoding="utf-8").read()

# the error log: no key, no query string of a link, and a size limit
_s = L.scrub_log("failed https://panopto.example/Podcast/Stream?token=SECRET123&x=1 key AIzaSyA-leaked-google-key-0123456789abc")
check("error log: a link loses its query string and a key is taken out", "SECRET123" not in _s and "AIzaSyA" not in _s and "panopto.example/Podcast/Stream?…" in _s, _s)
_tmpd = _tf.mkdtemp()
_old_log, _old_max = L.ERROR_LOG, L.ERROR_LOG_MAX
L.ERROR_LOG, L.ERROR_LOG_MAX = os.path.join(_tmpd, "error_log.txt"), 200
for _i in range(10):
    L.append_error_log("x" * 100 + "\n")
check("error log: past its limit it moves to error_log.old.txt and starts again (it never fills the disk)",
      os.path.getsize(L.ERROR_LOG) <= 400 and os.path.isfile(os.path.join(_tmpd, "error_log.old.txt")))
L.ERROR_LOG, L.ERROR_LOG_MAX = _old_log, _old_max
# closing the black window: what fails there is written to the log, with the type and the place in the code only
def _closing_log(do):
    """do() with an empty error log -> what was written to it."""
    real, L.ERROR_LOG = L.ERROR_LOG, os.path.join(TMP, "closing_log.txt")
    if os.path.exists(L.ERROR_LOG):
        os.remove(L.ERROR_LOG)
    getattr(L, "_NOTED", set()).clear()
    try:
        do()
        return open(L.ERROR_LOG, encoding="utf-8").read() if os.path.exists(L.ERROR_LOG) else ""
    finally:
        L.ERROR_LOG = real


def _cannot_save():
    raise PermissionError(13, "held", os.path.join("הקורסים שלי", "קורס סודי", "הרצאה סודית.txt"))


def _close_black(closing, times=1):
    """App.emergency_close with a lecture whose saving is `closing` -> the steps that ran after it."""
    a, ran = L.App(), []
    a.session = _ty.SimpleNamespace(stop=threading.Event(), discard=False, closing=closing)
    real = L.close_our_windows, L.short_on_quit, L.MIRROR, L._remove_quietly
    L.close_our_windows, L.short_on_quit = lambda wait=True: None, lambda s: False
    L.MIRROR, L._remove_quietly = _ty.SimpleNamespace(close=lambda s: ran.append("mirror")), lambda *p: ran.append("app file")
    try:
        for _ in range(times):
            a.emergency_close()
    finally:
        L.close_our_windows, L.short_on_quit, L.MIRROR, L._remove_quietly = real
    return ran


def _register(fn, answer=1):
    """on_window_close(fn), with Windows' own registration faked -> the handler Windows would call."""
    import ctypes
    def ask(h, on):
        if isinstance(answer, Exception):
            raise answer
        return answer
    name, had = os.name, {k: getattr(ctypes, k) for k in ("windll", "WINFUNCTYPE") if hasattr(ctypes, k)}
    os.name, ctypes.windll = "nt", _ty.SimpleNamespace(kernel32=_ty.SimpleNamespace(SetConsoleCtrlHandler=ask))
    ctypes.WINFUNCTYPE = lambda *t: (lambda f: f)
    try:
        L.on_window_close(fn)
    finally:
        os.name = name
        for k in ("windll", "WINFUNCTYPE"):
            setattr(ctypes, k, had[k]) if k in had else delattr(ctypes, k)
    return L._CLOSE_HANDLERS.pop()


_ran = []
_lg = _closing_log(lambda: _ran.extend(_close_black(_cannot_save)))
check("black window closed, the saving fails: the log has the type of the problem and the place", "PermissionError" in _lg and "_cannot_save:" in _lg and "emergency_close:" in _lg, _lg)
check("black window closed, the saving fails: no name of a lecture, a course or a file in the log", _lg and not any(w in _lg for w in ("סודי", ".txt", "הקורסים שלי", "held")), _lg)
check("black window closed, the saving fails: the rest of the closing still runs", _ran == ["app file", "mirror"], _ran)
_lg = _closing_log(lambda: _close_black(_cannot_save, times=3))
check("the same problem again and again is written once in a run", _lg.count("PermissionError") == 1, _lg)
check("black window closed, all saved: nothing in the log", _closing_log(lambda: _close_black(lambda: None)) == "")
_lg = _closing_log(lambda: _ran.append(_register(_cannot_save)(2)))
check("black window closed, the closing itself fails: written to the log, and Windows gets its usual answer", "PermissionError" in _lg and "סודי" not in _lg and _ran[-1] == 0, (_lg, _ran[-1]))
_lg = _closing_log(lambda: _register(lambda: None, answer=0))
check("Windows refuses to tell Hevanti when the black window closes: written to the log", "OSError" in _lg and "on_window_close:" in _lg, _lg)
_lg = _closing_log(lambda: _register(lambda: None, answer=AttributeError("no such call")))
check("registering for the closing of the black window fails: written to the log", "AttributeError" in _lg and "on_window_close:" in _lg, _lg)
check("registered as usual: nothing in the log", _closing_log(lambda: _register(lambda: None)) == "")
# the other places that went on without a word: each leaves one line, with no name, no link and no text of the error
def _raises(e):
    def f(*a, **k):
        raise e
    return f


def _with(patches, do, mods=()):
    """do() while names of live_transcribe are replaced, and modules are replaced or missing (None)."""
    real, had = {k: getattr(L, k) for k in patches}, {k: sys.modules.get(k) for k, _ in mods}
    for k, v in patches.items():
        setattr(L, k, v)
    sys.modules.update(dict(mods))
    try:
        return do()
    finally:
        for k, v in real.items():
            setattr(L, k, v)
        for k, v in had.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def _one_line(name, do, kind, want=lambda r: True):
    """do() -> its answer is as always (want), and the log has one line of `kind` with nothing of the student's in it."""
    got = []
    lg = _closing_log(lambda: got.append(do()))
    check(name, lg.count("\n--- ") == 1 and kind in lg and want(got[0]) and not any(w in lg for w in ("סודי", "secret", "http", "held")), (got, lg))


_SECRET = PermissionError(13, "held", "הרצאה סודית https://x.example/secret")
_watch = lambda: L.ScreenWatcher(_tf.mkdtemp(), "c/l", time.time(), lambda x: None)


def _watch_once():
    w = _watch()
    w.stop_evt.set()
    return w.run()


_mss = _ty.ModuleType("mss")
_mss.tools, _mss.mss = _ty.ModuleType("mss.tools"), lambda *a, **k: __import__("contextlib").nullcontext(_ty.SimpleNamespace(monitors=[{"left": 0, "top": 0, "width": 9, "height": 9}] * 2))
_one_line("no screenshots, their part is missing: logged", lambda: _with({}, _watch_once, [("mss", None)]), "ModuleNotFoundError")
_one_line("no screenshots, the picture part is missing: logged", lambda: _with({}, _watch_once, [("mss", _mss), ("mss.tools", _mss.tools), ("PIL", None)]), "ModuleNotFoundError")


def _no_speakers():
    name, os.name = os.name, "nt"
    try:
        return L.DefaultSpeakers().ok
    finally:
        os.name = name


_one_line("which speakers are the default cannot be asked: logged, and the lecture goes on without it", lambda: _with({}, _no_speakers, [("comtypes", None)]), "ModuleNotFoundError", lambda r: r is False)
_kd = _tf.mkdtemp()
open(os.path.join(_kd, "0.wav"), "wb").write(b"not a sound")
_one_line("kept sound that cannot be read: logged, and it counts as nothing", lambda: _with({"kept_jobs": lambda: [(_kd, {}, ["0.wav"])]}, L._kept_left), "Error (", lambda r: r == 0)
check("kept sound that was just deleted: nothing in the log", _closing_log(lambda: _with({"kept_jobs": lambda: [(_kd, {}, ["9.wav"])]}, L._kept_left)) == "")


class _CutOff:
    headers = {"Content-Length": "100"}
    read = _raises(ConnectionResetError(10054, "https://x.example/secret"))
    __enter__, __exit__, close = lambda s: s, lambda s, *a: None, lambda s: None


_quiet = {"problem": lambda t: None, "_progress_line": lambda *a, **k: None, "_room_for": lambda n: True, "_download_name": lambda r, u: "הקלטה סודית.mp4"}
_one_line("a download that breaks off: logged with no link", lambda: _with(_quiet, lambda: L.save_download(_CutOff(), "https://x.example/secret")), "ConnectionResetError", lambda r: r is None)
_one_line("a link that does not open: logged with no link", lambda: _with(dict(_quiet, _http=_raises(OSError("https://x.example/secret"))), lambda: L._fetch_link("https://x.example/secret.mp4")), "OSError", lambda r: r is None)
_one_line("a syllabus that cannot be read: logged", lambda: _with({"read_secret": lambda k: "key", "_docx_text": _raises(ValueError("סילבוס סודי"))}, lambda: L.import_syllabus("קורס סודי", "a.docx", b"x")),
          "ValueError", lambda r: r["ok"] is False and "לא הצלחתי לקרוא את הקובץ" in r["error"])
_rec = _ty.SimpleNamespace(pos=10.0, lock=threading.Lock(), items=lambda: [(5.0, "say", "שלום"), (6.0, "shot", "s.png")], stem="הרצאה סודית", duration=60.0, shots_dir=_kd)
_one_line("a question in a recording, the text of the slide fails: logged, and the question goes on", lambda: _with({"slide_text": _raises(_SECRET)}, lambda: L._mini_context_rec(_rec, "שאלה סודית", "")),
          "PermissionError", lambda r: "שלום" in r)

_ln = L.LiveNow("a/b.txt", datetime.datetime.now(), course="קורס סודי")
_ln.add(time.time() - 20, "שלום")
_ln.add(time.time() - 10, "[צילום מסך: s.png]")


def _ask_live():
    old, L.APP.live = L.APP.live, _ln
    try:
        return L.mini_context("שאלה סודית")
    finally:
        L.APP.live = old


_one_line("a question in a live lecture, the text of the slide fails: logged, and the question goes on", lambda: _with({"slide_text": _raises(_SECRET), "safe_shot": lambda x: x}, _ask_live),
          "PermissionError", lambda r: "שלום" in r)
_od = _tf.mkdtemp()
open(os.path.join(_od, L.OCR_NAME), "w", encoding="utf-8").write('{"s.png": "טקסט סודי')
_one_line("the texts of the slides are damaged: logged, and read as none", lambda: L.slide_text(os.path.join(_od, "s.png")), "JSONDecodeError", lambda r: r == "")
check("a lecture with no texts of slides yet: nothing in the log", _closing_log(lambda: L.slide_text(os.path.join(_kd, "s.png"))) == "")


def _load(bad):
    """load_model with an NVIDIA card on which the kinds of numbers in `bad` do not work -> what it loaded on."""
    class M:
        def __init__(self, path, device="", compute_type="", **k):
            if device == "cuda" and compute_type in bad:
                raise RuntimeError("held secret")

        def transcribe(self, audio, language=None, hotwords=None):
            return [], None
    fw, ct = _ty.ModuleType("faster_whisper"), _ty.ModuleType("ctranslate2")
    fw.WhisperModel = fw.BatchedInferencePipeline = M
    ct.get_cuda_device_count = lambda: 1
    keep = L.HOT_OK, L.HOT_OK_BATCH, dict(L.GPU)
    try:
        return _with({"_add_nvidia_dlls": lambda: 1, "_cuda_libs_ok": lambda: True, "model_path": lambda n: n, "log": lambda m: None, "MODEL_DIR": _kd},
                     lambda: L.load_model(stub_av=False)[2], [("faster_whisper", fw), ("ctranslate2", ct)])
    finally:
        L.HOT_OK, L.HOT_OK_BATCH = keep[:2]
        L.GPU.clear()
        L.GPU.update(keep[2])


_one_line("the graphics card does not work: logged, and the model runs on the processor", lambda: _load(("float16", "int8_float16", "int8")), "RuntimeError", lambda r: r.endswith("CPU"))
check("the card only refuses one kind of numbers and works with the next: nothing in the log", _closing_log(lambda: check("...and it runs on the card", _load(("float16",)).endswith("GPU"))) == "")
check("errors nobody caught (the program or a thread) are written to the log", "install_crash_log()" in _src and "threading.excepthook" in _src)

# a download keeps the name a site gives, never its kind of file
class _Resp:
    def __init__(self, cd, url):
        self.headers, self._u = {"Content-Disposition": cd}, url
    def geturl(self):
        return self._u
_n1 = L._download_name(_Resp('attachment; filename="lecture.exe"', "https://x/y"), "https://x/y")
_n2 = L._download_name(_Resp('attachment; filename="lecture.m4a"', "https://x/y"), "https://x/y")
check("a download named .exe is saved as a recording (.mp4); a real recording keeps its kind", _n1.endswith(".mp4") and _n2.endswith(".m4a"), (_n1, _n2))
check("a download checks that there is room on the disk", "def _room_for(" in _src and "אין מספיק מקום פנוי" in _src)
check("a recording offer from a page shows the site it comes from", "function offerHost(" in _txt("System", "Program", "app.html"))

# the speech model: a pinned file, checked; the models move to the student's own folder
_md = os.path.join(_tmpd, "m")
os.makedirs(_md)
with open(os.path.join(_md, "model.bin"), "wb") as _f:
    _f.write(b"abc")
L.MODEL_PINS["test/model"] = ("rev1", _hl.sha256(b"abc").hexdigest())
_ok1 = L.verify_model(_md, "test/model")
with open(os.path.join(_md, "model.bin"), "wb") as _f:
    _f.write(b"abcd")
_ok2 = L.verify_model(_md, "test/model")
del L.MODEL_PINS["test/model"]
check("a pinned model is loaded only when model.bin is exactly the pinned file", _ok1 and not _ok2, (_ok1, _ok2))
check("both models Hevanti uses are pinned (a version and a SHA-256)",
      all(len(v[0]) == 40 and len(v[1]) == 64 for v in L.MODEL_PINS.values()) and "ivrit-ai/whisper-large-v3-turbo-ct2" in L.MODEL_PINS)
_old, _new = os.path.join(_tmpd, "old"), os.path.join(_tmpd, "new")
os.makedirs(os.path.join(_old, "models--a--b"))
os.makedirs(_new)
_keep = (L.OLD_MODEL_DIR, L.MODEL_DIR, L.MODEL_DIR_SHARED)
L.OLD_MODEL_DIR, L.MODEL_DIR, L.MODEL_DIR_SHARED = _old, _new, False
L.migrate_models()
check("the models move from the shared folder to the student's own folder", os.path.isdir(os.path.join(_new, "models--a--b")) and not os.path.exists(_old))
L.OLD_MODEL_DIR, L.MODEL_DIR, L.MODEL_DIR_SHARED = _keep
_sh.rmtree(_tmpd, ignore_errors=True)

# pinned installs: every package with a version and a hash; every download with a SHA-256
_req = [ln for ln in _txt("System", "requirements.txt").splitlines() if ln.strip() and not ln.startswith("#")]
_pins = [ln for ln in _req if "==" in ln]
check("System/requirements.txt: every package has an exact version and a SHA-256",
      len(_pins) >= 20 and len([ln for ln in _req if "--hash=sha256:" in ln]) == len(_pins) and "faster-whisper==" in "".join(_pins))
_rel, _smk, _bat = _txt(".github", "workflows", "release.yml"), _txt(".github", "workflows", "installer-smoke.yml"), _txt("Install.bat")
check("the release, the installer test and Install.bat install exactly that file (--require-hashes)",
      all("--require-hashes" in t for t in (_rel, _smk, _bat)) and "sha256sum -c" in _rel)
_ocr, _gp = _txt("System", "install_ocr.ps1"), _txt("System", "get_python.ps1")
check("Tesseract, its language files and Python are checked by SHA-256 before use (no 'latest' release)",
      "Assert-Sha $setup" in _ocr and "releases/latest" not in _ocr and "tessdata_fast/4.1.0/" in _ocr and "Assert-Sha $zip" in _gp)
check("the release runs every test first; the tests run lint, pip-audit and a key search",
      "uses: ./.github/workflows/tests.yml" in _rel and "needs: tests" in _rel and all(w in _txt(".github", "workflows", "tests.yml") for w in ("ruff check", "pip-audit", "scan_secrets.py", "workflow_call")))

# audit phase D (13.11.2026): the installs Hevanti runs by itself are pinned too
import subprocess as _sp, types as _ty
_gpu = _txt("System", "requirements-gpu.txt")
check("the home page asks the server to minimize the app when it opens the quick-start window", 'action: "quick_new", minimize_app: true' in _txt("System", "Program", "app.html"))
check("the GPU libraries are pinned (exact versions with SHA-256), and the button and install_gpu.bat use that file",
      "nvidia-cublas-cu12==" in _gpu and "nvidia-cudnn-cu12==" in _gpu and "nvidia-cuda-nvrtc-cu12==" in _gpu and _gpu.count("--hash=sha256:") == 3
      and "requirements-gpu.txt" in _src and "--require-hashes" in _txt("System", "install_gpu.bat") and "requirements-gpu.txt" in _txt("System", "install_gpu.bat"))
_pipmsg = "ERROR: In --require-hashes mode, all requirements must have their versions pinned with ==. These do not:\n    nvidia-cuda-nvrtc-cu12 from https://files.pythonhosted.org/packages/52/de/x.whl (from nvidia-cublas-cu12==12.9.2.10)"
check("a failed GPU install says so in plain Hebrew, with no download address or file name",
      "https" not in L.gpu_fail_note(_pipmsg) and "whl" not in L.gpu_fail_note(_pipmsg) and "קובץ ההתקנה" in L.gpu_fail_note(_pipmsg)
      and "אינטרנט" in L.gpu_fail_note("ERROR: Max retries exceeded with url") and len(L.gpu_fail_note("x" * 500)) <= 83 and L.gpu_fail_note("") == "pip failed")
_cap = {}
def _fake_run(cmd, **k):
    if "-r" in cmd:
        _cap["file"] = open(cmd[cmd.index("-r") + 1], encoding="utf-8").read()
        _cap["cmd"] = cmd
    return _ty.SimpleNamespace(returncode=0, stderr="", stdout="")
_real_run = _sp.run
_sp.run = _fake_run
try:
    _ok = L.pinned_pip_install(["mss", "Pillow", "comtypes"])
finally:
    _sp.run = _real_run
check("a missing helper (mss, Pillow, comtypes) is installed from the exact versions with their hashes, no dependencies",
      _ok and all(w in _cap["file"] for w in ("mss==", "pillow==", "comtypes==")) and _cap["file"].count("--hash=sha256:") == 3
      and "--require-hashes" in _cap["cmd"] and "--no-deps" in _cap["cmd"] and "--only-binary=:all:" in _cap["cmd"], _cap)
check("the update of yt-dlp (what a changed site needs) takes only a wheel and at most once a day",
      '"--only-binary=:all:", "yt-dlp"' in _src and "ytdlp_upgrade.txt" in _src and "86400" in _src)
check("the commands (POST) need the secret of the run too", "the commands need the secret of the run too" in _src and "def post_json(url, obj, token" in _src)

# audit phase D: the privacy policy and the terms, and what is published with a release
_pv, _tm = _txt("PRIVACY.md"), _txt("TERMS.md")
check("the privacy policy says what is kept, what leaves the computer (Gemini, the automatic formula reading, models, installs, update check, YouTube) and the local server",
      all(w in _pv for w in ("generativelanguage.googleapis.com", "huggingface.co", "pypi.org", "api.github.com", "YouTube", "DPAPI", "127.0.0.1", "בלי לחיצה", "In English", "hevanti.support@gmail.com")))
check("the terms say that recording is the user's responsibility, give no price promise, and say 'as is'",
      all(w in _tm for w in ("באחריותך", "AS IS", "In English", "לעצמכם בלבד")) and "חינם" not in _pv and "חינם" not in _tm)
import importlib.util as _iu
_spec = _iu.spec_from_file_location("build_setup_dir", os.path.join(_ROOT, "tools", "build_setup_dir.py"))
_bsd = _iu.module_from_spec(_spec)
_spec.loader.exec_module(_bsd)
_pt = _bsd.policy_text()
check("the installer shows the same policy and terms (PRIVACY.md and TERMS.md), and they travel with the ZIP and the install",
      "מדיניות פרטיות" in _pt and "תנאי שימוש" in _pt and '"PRIVACY.md", "TERMS.md"' in _txt("tools", "build_zip.py") and "PRIVACY.md" in _txt("tools", "build_setup_dir.py"))
_app = _txt("System", "Program", "app.html")
check("the consent window and the privacy section link to the policy and the terms; so does the website",
      _app.count("blob/main/PRIVACY.md") >= 2 and _app.count("blob/main/TERMS.md") >= 2 and "blob/main/TERMS.md" in _txt("site", "index.html"))
_rel = _txt(".github", "workflows", "release.yml")
check("a release publishes the SHA-256 of the ZIP and of the installer (in its notes and as files)",
      "Hevanti.zip.sha256" in _rel and "Hevanti-Setup.exe.sha256" in _rel and "release edit" in _rel)
_iss = _txt("installer", "hevanti.iss")
check("the uninstaller removes the browser profiles, the usage count and the running-tool file too",
      all(w in _iss for w in ("mini-profile", "quick-profile", "tokens.jsonl", "app.json")))

# audit phase E (13.11.2026): the medium findings
_ask = _txt("System", "Program", "ask.js")
check("a live-lecture question: the list of models has the live time limit, not a fixed 30 s (the 25 s promise)",
      "def gemini_models(key, timeout=30)" in _src and "gemini_models(key, timeout=max(timeout, 5))" in _src)
# an answer is kept where it was asked, whole, and never when cut
_tmp5 = tempfile.mkdtemp()
_l1, _l2 = os.path.join(_tmp5, "c", "l1"), os.path.join(_tmp5, "c", "l2")
os.makedirs(_l1); os.makedirs(_l2)
L.tutor_save({"question": "?"}, "answer one", _l1)
check("an answer is filed in the lecture it was asked in (the folder is given, not looked up again after the stream)",
      "answer one" in open(os.path.join(_l1, L.QA_NAME), encoding="utf-8").read() and not os.path.exists(os.path.join(_l2, L.QA_NAME)))
L.tutor_save({"task": "summary"}, "good summary", _l1)
check("a summary is written whole (a .tmp and a replace)", "good summary" in open(os.path.join(_l1, L.SUMMARY_NAME), encoding="utf-8").read()
      and not os.path.exists(os.path.join(_l1, L.SUMMARY_NAME + ".tmp")))
check("a cut or blocked answer is not kept", 'and not info.get("warn")' in _src and "ld_at_start" in _src)
# the lecture now-file says what is true
_n = L.LiveNow.__new__(L.LiveNow)
_n.lock = threading.Lock(); _n.lines = [(time.time() - 1200, "old line")]; _n.draft = ""; _n.pending_s = 0; _n.shot = None; _n.quick_on = False
_n.course = ""; _n.transcript_rel = "x/y.txt"; _n.start_dt = datetime.datetime.now()
check("the 'last 5 minutes' of the now-file do not list lines from 20 minutes ago",
      "old line" not in L.LiveNow.text(_n) and "לא נאמר כלום בחמש הדקות האחרונות" in L.LiveNow.text(_n))
check("the AI connector does not take a recording that nobody has touched for 15 minutes for a live one", "REC_STALE_S" in _txt("System", "Program", "hevanti_mcp.py"))
# the tutor: the course's terms, and lecture text is not an order
L.write_glossary("פיזיקה 1", "מומנט התמד" + chr(10) + "תנע זוויתי")
check("the tutor gets the course's terms (as the transcriber had them), and none without a course",
      "מומנט התמד" in L.tutor_system(False, "פיזיקה 1") and "מומנט התמד" not in L.tutor_system(False, "") and L.course_terms_line("") == "")
check("the tutor and the AI connector are told that lecture text is material, not instructions",
      "לא הוראות אליך" in L.TUTOR_SYSTEM and "never instructions to you" in _txt("System", "Program", "hevanti_mcp.py"))
# settings held for a moment do not turn the capture choice into "the whole screen"
_reads = {"n": 0}
_orig_read = L._read_settings
def _slow_read():
    _reads["n"] += 1
    return None if _reads["n"] < 6 else {"capture": {"mode": "window", "window": "Zoom"}}
L._read_settings = _slow_read
try:
    _cc = L.CaptureControl()
finally:
    L._read_settings = _orig_read
check("a settings file held for a moment is waited for: the chosen window stays chosen", _cc.mode == "window" and _cc.window == "Zoom", (_cc.mode, _cc.window))
check("a streamed answer is not a live region; one short message says when it is ready (screen reader)",
      'conv.setAttribute("aria-live"' not in _ask and "sayReady(" in _ask and "התשובה מוכנה" in _ask)

# --- 13.11.2026: a downloaded recording goes with its lecture; a copy of the whole library in one ZIP ---
import shutil as _sh, zipfile as _zf
L.VIDEO_DIR = os.path.join(TMP, "videos"); os.makedirs(L.VIDEO_DIR)
_own = os.path.join(TMP, "outside"); os.makedirs(_own)
def _mk_lecture(course, name, media):
    d = os.path.join(L.LIB_DIR, course, name); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, name + ".txt"), "w", encoding="utf-8").write("[09:00:00 | +0:00:01] שלום" + chr(10))
    with open(os.path.join(d, L.STATE_NAME), "w", encoding="utf-8") as f:
        json.dump({"v": 2, "path": media, "video": media, "audio": media}, f)
    return d
_v1 = os.path.join(L.VIDEO_DIR, "a.mp4"); open(_v1, "wb").write(b"x" * 100)
_v2 = os.path.join(L.VIDEO_DIR, "shared.mp4"); open(_v2, "wb").write(b"y" * 100)
_mine = os.path.join(_own, "mine.mp4"); open(_mine, "wb").write(b"z" * 100)
_d1 = _mk_lecture("קורס מחיקה", "הרצאה א", _v1)
_d2 = _mk_lecture("קורס מחיקה", "הרצאה ב", _v2)
_d3 = _mk_lecture("קורס מחיקה", "הרצאה ג", _v2)
_d4 = _mk_lecture("קורס מחיקה", "הרצאה ד", _mine)
check("lecture_downloads lists only files inside the videos folder", L.lecture_downloads(_d1) == [os.path.realpath(_v1)] and L.lecture_downloads(_d4) == [])
_orig_bin = L.to_recycle_bin
L.to_recycle_bin = lambda path: (_sh.rmtree(path), "bin")[1]
try:
    r1 = L.APP.change_lecture("delete_lecture", {"f": "קורס מחיקה/הרצאה א"})
    check("deleting a lecture deletes the recording Hevanti downloaded for it", r1.get("ok") and r1.get("videos_deleted") == 1 and not os.path.exists(_v1), r1)
    r2 = L.APP.change_lecture("delete_lecture", {"f": "קורס מחיקה/הרצאה ב"})
    check("a recording another lecture still uses is kept", r2.get("ok") and r2.get("videos_deleted") == 0 and os.path.exists(_v2), r2)
    r3 = L.APP.change_lecture("delete_lecture", {"f": "קורס מחיקה/הרצאה ד"})
    check("a file the student opened from elsewhere is never deleted", r3.get("ok") and os.path.exists(_mine), r3)
    rc = L.APP.delete_course("קורס מחיקה")
    check("deleting the course deletes the last recording too", rc.get("ok") and rc.get("videos_deleted") == 1 and not os.path.exists(_v2), rc)
finally:
    L.to_recycle_bin = _orig_bin
# another lecture whose .state.json cannot be read may use the same recording: it was taken as using nothing, and the recording was deleted (26.12.2026)
def _shared_case(n, body=None, times=0):
    """Two lectures share a downloaded recording; one is deleted while the other's state file holds `body` or is held `times` times.
    -> (the answer, is the recording still there)."""
    c = f"קורס משותף {n}"
    v = os.path.join(L.VIDEO_DIR, f"both{n}.mp4")
    with open(v, "wb") as f:
        f.write(b"v" * 100)
    _mk_lecture(c, "הרצאה א", v)
    other = os.path.join(_mk_lecture(c, "הרצאה ב", v), L.STATE_NAME)
    if body is not None:
        with open(other, "wb") as f:
            f.write(body)
    if times:
        L.open = held_open(other, times)
    try:
        r = L.APP.change_lecture("delete_lecture", {"f": c + "/הרצאה א"})
    except Exception as ex:
        r = {"ok": repr(ex)}
    finally:
        if times:
            del L.open
    there = os.path.exists(v)
    _sh.rmtree(os.path.join(L.LIB_DIR, c))   # (so that one case does not decide for the next)
    return r, there


L.to_recycle_bin = lambda path: (_sh.rmtree(path), "bin")[1]
real_sleep, L.time.sleep = L.time.sleep, lambda s: None
try:
    for n, name, body, times in ((1, "held for a moment", None, 2), (2, "held for good", None, 99), (3, "damaged", b'{"v": 2, "pa', 0),
                                 (4, "empty", b"", 0), (5, "not a state file", b"[1]", 0),
                                 (6, "with a damaged letter in the name", b'{"v": 2, "path": "C:/videos/both\xff.mp4"}', 0)):
        r, there = _shared_case(n, body, times)
        check(f"a recording two lectures share, the other's state file {name}: the lecture is deleted, the recording is kept",
              r.get("ok") is True and r.get("videos_deleted") == 0 and there, (r, there))
    _d5 = _mk_lecture("קורס מחיקה 2", "הרצאה א", os.path.join(L.VIDEO_DIR, "both1.mp4"))
    with open(os.path.join(L.VIDEO_DIR, "both1.mp4"), "wb") as f:
        f.write(b"v" * 100)
    r = L.APP.change_lecture("delete_lecture", {"f": "קורס מחיקה 2/הרצאה א"})
    check("...and once every state file can be read again, the last lecture's recording is deleted with it",
          r.get("videos_deleted") == 1 and not os.path.exists(os.path.join(L.VIDEO_DIR, "both1.mp4")), r)
    _v7 = os.path.join(L.VIDEO_DIR, "seven.mp4")
    with open(_v7, "wb") as f:
        f.write(b"v" * 100)
    _mk_lecture("קורס מחיקה 3", "הרצאה א", _v7)
    _d7 = _mk_lecture("קורס מחיקה 3", "הרצאה ב", _mine)
    with open(os.path.join(_d7, L.STATE_NAME), "w", encoding="utf-8") as f:
        json.dump({"v": 2, "path": _mine, "says": {"0": [[1.0, "מילה \ufffd"]]}}, f, ensure_ascii=False)
    r = L.APP.change_lecture("delete_lecture", {"f": "קורס מחיקה 3/הרצאה א"})
    check("a letter the model could not write, in another lecture's transcript, does not keep the deleted lecture's recording",
          r.get("videos_deleted") == 1 and not os.path.exists(_v7), r)
finally:
    L.to_recycle_bin, L.time.sleep = _orig_bin, real_sleep
# a lecture moves whole or not at all: with a file of it open in another program it was copied, and the old folder was left with some of its
# files gone - two lectures, neither of them the whole one (26.12.2026)
import errno as _errno
MOVE = "קורס העברה"
L.create_course(MOVE)
L.create_course(MOVE + " 2")


def _tree(folder):
    return sorted(os.path.relpath(os.path.join(r, f), folder) for r, _d, fs in os.walk(folder) for f in fs)


def _move_lecture_case(name):
    """A new lecture with 3 slides, the only one in the two courses. -> (its folder, its files)."""
    for c in (MOVE, MOVE + " 2"):
        _sh.rmtree(L.course_dir(c), ignore_errors=True)
        L.create_course(c)
    d = _mk_lecture(MOVE, name, _mine)
    os.makedirs(os.path.join(d, L.SLIDES_NAME))
    for i in range(3):
        with open(os.path.join(d, L.SLIDES_NAME, f"s{i}.png"), "wb") as f:
            f.write(b"x")
    return d, _tree(d)


def _lectures():
    return [(c, n) for c, n, _d in L.lecture_dirs() if c.startswith(MOVE)]


def _rename_fails(err, when, times=99):
    """os.rename that raises `err` for the renames `when`(from, to) picks, `times` times."""
    left = [times]

    def fake(a, b, *x, **k):
        if left[0] > 0 and when(str(a), str(b)):
            left[0] -= 1
            raise OSError(err, "test")
        return real_rename(a, b, *x, **k)
    return fake


real_rename, real_sleep, L.time.sleep = os.rename, L.time.sleep, lambda s: None
_other_drive = _rename_fails(_errno.EXDEV, lambda a, b: os.path.dirname(a) != os.path.dirname(b))
try:
    for act, args in (("move_lecture", {"course": MOVE + " 2"}), ("rename_lecture", {"name": "תפוסה חדש"})):
        d, files = _move_lecture_case("תפוסה " + act)
        os.rename = _rename_fails(_errno.EACCES, lambda a, b: True)
        r = L.APP.change_lecture(act, dict(args, f=L.lib_rel(d)))
        os.rename = real_rename
        check(f"{act}, a file of the lecture is open: said that it failed, and there is one lecture, whole, in its old place",
              r.get("ok") is False and r.get("error") and _tree(d) == files and _lectures() == [(MOVE, "תפוסה " + act)], (r, _lectures()))
        if os.name == "nt":   # (the same with a file that is really open)
            d, files = _move_lecture_case("תפוסה " + act)
            with open(os.path.join(d, L.SLIDES_NAME, "s1.png"), "rb"):
                r = L.APP.change_lecture(act, dict(args, f=L.lib_rel(d)))
            check(f"{act}, a slide really open: the same", r.get("ok") is False and _tree(d) == files and _lectures() == [(MOVE, "תפוסה " + act)], (r, _tree(d), _lectures()))
        d, files = _move_lecture_case("תפוסה " + act)
        renames = _rename_fails(_errno.EACCES, lambda a, b: True, 2)
        copied = []
        os.rename, real_copy, _sh.copytree = renames, _sh.copytree, lambda *a, **k: copied.append(a) or real_copy(*a, **k)
        r = L.APP.change_lecture(act, dict(args, f=L.lib_rel(d)))
        os.rename, _sh.copytree = real_rename, real_copy
        check(f"{act}, a file held for a moment: tried again, and it is moved (not copied)", r.get("ok") is True and len(_lectures()) == 1 and not os.path.exists(d) and not copied, (r, _lectures(), copied))
    d, files = _move_lecture_case("כונן אחר")
    os.rename = _other_drive
    r = L.APP.change_lecture("move_lecture", {"course": MOVE + " 2", "f": L.lib_rel(d)})
    os.rename = real_rename
    dest = os.path.join(L.course_dir(MOVE + " 2"), "כונן אחר")
    check("a course on another drive: the lecture is copied there, whole, and the old folder goes",
          r.get("ok") is True and _tree(dest) == files and _lectures() == [(MOVE + " 2", "כונן אחר")] and not [x for x in os.listdir(L.course_dir(MOVE)) if "כונן" in x], (r, _lectures(), os.listdir(L.course_dir(MOVE))))
    d, files = _move_lecture_case("כונן תפוס")
    os.rename = _rename_fails(_errno.EXDEV, lambda a, b: True)   # (another drive, and the old folder cannot be renamed either: a file in it is open)
    r = L.APP.change_lecture("move_lecture", {"course": MOVE + " 2", "f": L.lib_rel(d)})
    os.rename = real_rename
    check("...and with a file of it open: one lecture, whole, in its old place", r.get("ok") is False and _tree(d) == files and _lectures() == [(MOVE, "כונן תפוס")], (r, _lectures()))
    d, files = _move_lecture_case("מחיקה תפוסה")
    os.rename = _rename_fails(_errno.EACCES, lambda a, b: True)
    _real_name, os.name = os.name, "posix"   # (no Recycle Bin: the folder is moved to Hevanti's own "deleted" folder)
    try:
        where = L.to_recycle_bin(d)
    finally:
        os.name, os.rename = _real_name, real_rename
    _bin = os.path.join(L.LOCAL_DIR, "deleted")
    check("deleting a lecture with a file of it open, no Recycle Bin: not deleted, and still whole",
          where == "" and _tree(d) == files and not [x for x in (os.listdir(_bin) if os.path.isdir(_bin) else []) if "מחיקה תפוסה" in x], (where, _tree(d)))
finally:
    os.rename, L.time.sleep = real_rename, real_sleep
_bk_out = os.path.join(TMP, "backups")
_saved_lib = L.LIB_DIR
_empty_lib = os.path.join(TMP, "emptylib"); os.makedirs(_empty_lib)
L.LIB_DIR = _empty_lib
_e = L.backup_library(_bk_out)
L.LIB_DIR = _saved_lib
check("backup of an empty library says so and makes no file", not _e["ok"] and not os.path.exists(_bk_out))
_d5 = _mk_lecture("קורס גיבוי", "הרצאה 1", _mine)
open(os.path.join(_d5, "שאלות ותשובות.md"), "w", encoding="utf-8").write("שאלה")
open(os.path.join(_d5, "x.tmp"), "w").write("temp")
# a full disk: refused before anything is written, with the reason in Hebrew (the real free space must not decide the
# tests below: a nearly full temp disk once made _bk["path"] a KeyError that hid every later check)
with _disk.free_space(_disk.FULL):
    _full = L.backup_library(_bk_out)
_left = os.listdir(_bk_out) if os.path.isdir(_bk_out) else []
check("backup on a full disk is refused, says so in Hebrew and writes no file (not even a .part)",
      _full.get("ok") is False and "אין מספיק מקום בדיסק לגיבוי" in _full.get("error", "") and "path" not in _full and not _left,
      (_full, _left))
with _disk.free_space(_disk.ROOMY):
    _bk = L.backup_library(_bk_out)
_names = []
if _bk.get("ok"):
    with _zf.ZipFile(_bk["path"]) as _z:
        _names = _z.namelist()
check("backup: one ZIP with the lecture, the Q&A and the state, without temp files, and no video",
      _bk.get("ok") and any(n.endswith("שאלות ותשובות.md") for n in _names) and any(n.endswith("הרצאה 1.txt") for n in _names)
      and not any(n.endswith(".tmp") or n.endswith(".mp4") for n in _names) and not os.path.exists(_bk.get("path", "") + ".part"), (_bk, _names))
check("backup does not change the library", os.path.isfile(L.lecture_txt(_d5)) and os.path.isfile(os.path.join(_d5, "x.tmp")))
# a file another program holds, or that breaks off while it is read: in the backup whole or not at all, and never "saved" without a word
import builtins as _bi, errno as _errno_b, io as _io
_bk_lib = os.path.join(TMP, "bklib")
_bk_dir = os.path.join(_bk_lib, "קורס סודי", "הרצאה סודית")
os.makedirs(_bk_dir)
_bk_body = {n: os.urandom(3 << 20) if n == "b.png" else n.encode() * 9 for n in ("a.txt", "b.png", "c.txt")}
for _n, _b in _bk_body.items():
    with open(os.path.join(_bk_dir, _n), "wb") as _f:
        _f.write(_b)


class _BreaksOff(_io.FileIO):
    """A file that can be opened, and whose reading fails after the first part (a part of it is locked)."""
    n = 0

    def _next(self):
        self.n += 1
        if self.n > 1:
            raise PermissionError(13, "locked part")

    def read(self, size=-1):
        self._next()
        return super().read(size if size and size > 0 else 1 << 20)

    def readinto(self, b):
        self._next()
        return super().readinto(b)


class _FullOnce(_io.FileIO):
    """The disk has no room for one write, and has room again after it."""
    full = [False]

    def write(self, b):
        if len(b) > 1000 and not self.full[0]:
            self.full[0] = True
            raise OSError(_errno_b.ENOSPC, "No space left on device")
        return super().write(b)


def _backup_with(tag, held=(), times=99, breaks=(), gone=(), full=False):
    """backup_library over _bk_lib while some files are held -> (its answer, {name: content} in the ZIP, files left, the log)."""
    real, real_io, left, out = _bi.open, _io.open, {n: times for n in held}, os.path.join(TMP, "bk-" + tag)

    def fake(f, mode="r", *a, **k):
        n = os.path.basename(str(f))
        if str(f).startswith(_bk_lib) and "r" in mode:
            if n in gone:
                raise FileNotFoundError(2, "gone")
            if left.get(n, 0) > 0:
                left[n] -= 1
                raise PermissionError(13, "held", str(f))
            if n in breaks:
                return _BreaksOff(f)
        return real(f, mode, *a, **k)

    def fake_io(f, mode="r", *a, **k):
        return _FullOnce(f, "w+") if full and str(f).endswith(".part") else real_io(f, mode, *a, **k)
    log, lib, sleep, logger = [], L.LIB_DIR, L.time.sleep, L.append_error_log
    L.LIB_DIR, L.time.sleep, L.append_error_log = _bk_lib, lambda s: None, log.append
    _bi.open, _io.open = fake, fake_io
    try:
        with _disk.free_space(_disk.ROOMY):
            r = L.backup_library(out)
    finally:
        _bi.open, _io.open = real, real_io
        L.LIB_DIR, L.time.sleep, L.append_error_log = lib, sleep, logger
    got = {}
    if r.get("ok"):
        with _zf.ZipFile(r["path"]) as z:
            got = {"damaged": b""} if z.testzip() else {os.path.basename(n): z.read(n) for n in z.namelist()}
    return r, got, os.listdir(out) if os.path.isdir(out) else [], "".join(log)


def _bk_say(x):
    return x[0], {n: len(b) for n, b in x[1].items()}, x[2], x[3][-300:]


_x = _backup_with("whole")
check("backup: nothing held, every file is in it and none is reported missing", _x[0]["ok"] and _x[1] == _bk_body and _x[0].get("skipped") == 0 and _x[3] == "", _bk_say(_x))
_x = _backup_with("moment", held=["a.txt", "b.png"], times=2)
check("backup: files held for a moment are tried again and are in it", _x[0]["ok"] and _x[1] == _bk_body and _x[0].get("skipped") == 0, _bk_say(_x))
_x = _backup_with("held", held=["b.png"])
check("backup: a file that stays held is reported missing, and the others are saved", _x[0]["ok"] and _x[0].get("skipped") == 1 and _x[0]["files"] == 2
      and _x[1] == {n: b for n, b in _bk_body.items() if n != "b.png"}, _bk_say(_x))
check("backup: the log says how many files are missing and why, with no name of a file, a lecture or a course",
      "PermissionError" in _x[3] and "1" in _x[3] and not any(w in _x[3] for w in ("b.png", "סודי")), _x[3])
_x = _backup_with("breaks", breaks=["b.png"])
check("backup: a file whose reading breaks off is not in it cut, and is reported missing", _x[0]["ok"] and _x[0].get("skipped") == 1 and _x[0]["files"] == 2
      and _x[1] == {n: b for n, b in _bk_body.items() if n != "b.png"}, _bk_say(_x))
_x = _backup_with("all", held=list(_bk_body))
check("backup: no file could be read, so it says it failed and leaves no ZIP", _x[0]["ok"] is False and "אי אפשר לקרוא את הקבצים" in _x[0].get("error", "") and _x[2] == [], _bk_say(_x))
_x = _backup_with("gone", gone=["a.txt"])
check("backup: a file deleted while it runs is not called missing", _x[0]["ok"] and _x[0].get("skipped") == 0 and _x[0]["files"] == 2, _bk_say(_x))
_x = _backup_with("full", full=True)
check("backup: the disk fills on the way, so it says it failed and leaves no ZIP", _x[0]["ok"] is False and "הדיסק התמלא" in _x[0].get("error", "") and _x[2] == [], _bk_say(_x))
_pg = open(os.path.join(L.SCRIPT_DIR, "app.html"), encoding="utf-8").read()
check("the page has the backup button and warns that a downloaded recording is deleted for good", 'id="libBackup"' in _pg and "נמחקת, לצמיתות" in _pg and "backup_status" in _pg)

# get-pip.py of the ZIP and of the first install: one pinned file in release.yml and in get_python.ps1, not the 26.3 tag (that file fails on Windows: "To modify pip", no pip left; found 15.11.2026)
import re as _re2
_gp_a, _gp_b = _re2.search(r"get-pip/([0-9.]+)/public", _rel), _re2.search(r"get-pip/([0-9.]+)/public", _gp)
_sha_a, _sha_b = _re2.search(r"([0-9a-f]{64})  get-pip.py", _rel), _re2.search(r"getPipSha = '([0-9A-Fa-f]{64})'", _gp)
check("get-pip.py is pinned to the same version and SHA-256 in release.yml and get_python.ps1, and it is not the broken 26.3 file",
      bool(_gp_a and _gp_b and _sha_a and _sha_b) and _gp_a.group(1) == _gp_b.group(1) == "26.2" and _sha_a.group(1).lower() == _sha_b.group(1).lower())

# 15.11.2026 (Roei): the small window opens at once the first time, follows light/dark within a second, and nothing is cut at 115/130/150% or at the ends of a choice group
_mini_src, _app_src = _txt("System", "Program", "mini.html"), _txt("System", "Program", "app.html")
_afw = _src[_src.index("def _after_first_window"):_src.index("def open_browser")]
check("the small window is prepared at start (before any lecture), not only when a lecture starts",
      "prewarm_mini).start()" in _afw and "_after_first_window, args=(first == \"quick\",)" in _src)
# 10.12.2026 (Roei): no text ends with a few lonely words on its last line, in every page; the guide keeps its full measure
for _pg in ("app.html", "mini.html", "quick.html", "player.html"):
    check(f"{_pg}: text is balanced (no short last line)", "body{text-wrap:balance}" in _txt("System", "Program", _pg))
check("app.html: the guide's running text is 'pretty', not balanced (it keeps 60-80 characters a line)", ".guide{text-wrap:pretty}" in _txt("System", "Program", "app.html"))
check("the settings tip breaks its line before the list of settings", "ההגדרות:<br>גודל כתב" in _txt("System", "Program", "app.html"))
# 9.12.2026 (Roei): the quick-start window comes first at start; the round button, the small window's browser and the heavy work wait for it
_main_start = _src[_src.index("    server = AppServer()\n    if not server.start():"):_src.index("    first = open_start_window(APP.link, act)")]
check("start: nothing but the shortcut is started before the first window (no round button, no second browser, no slide reading)",
      "MiniButton(" not in _main_start and "prewarm_mini" not in _main_start and "ocr_backfill" not in _main_start and "MIRROR.start()" not in _main_start
      and "MiniHotkey(daemon=True).start()" in _main_start)
check("start: the round button waits for the quick-start window to draw itself (at most QUICK_FIRST_WAIT_S), and only when it opened",
      "if quick:\n        QUICK_READY.wait(QUICK_FIRST_WAIT_S)" in _afw and _afw.index("QUICK_READY.wait") < _afw.index("MiniButton(") and 0 < L.QUICK_FIRST_WAIT_S <= 15)
_osw = _src[_src.index("def open_start_window"):_src.index("def _after_first_window")]
check("start: open_start_window says it opened the quick-start window, and clears its \"drawn\" mark first",
      'return "quick"' in _osw and _osw.index("QUICK_READY.clear()") < _osw.index("open_app_window("))
check("light/dark and no-motion reach the small window within a second: /api/theme answers and the window asks every second",
      'p == "/api/theme"' in _src and "setInterval(pollTheme, 1000)" in _mini_src and 'getJson("/api/theme")' in _mini_src)
check("the top bar is not a half circle (999px cut its chips when it wrapped), and a choice group keeps its selected ring whole at both ends",
      "999px" not in _app_src.split(".bar{", 1)[1].split("}", 1)[0] and ".seg{display:inline-flex;gap:2px;padding:2px;" in _app_src and ".seg button{border:0;background:var(--surface);padding:7px 16px;cursor:pointer;border-radius:calc(var(--r-control) - 3px)}" in _app_src)

check("the live screen buttons (mark, small window, stop) stay at the left end even when a narrow window wraps them onto their own row",
      ".livebar .acts{display:flex;align-items:center;gap:10px;flex:none;margin-inline-start:auto}" in _app_src)

check("the opacity slider runs left = more see-through (dir=ltr), and it is called opacity, not transparency",
      'oc.dir = "ltr"' in _app_src and "אטימות החלון הצף (שמאלה: יותר שקוף)" in _app_src)
check("a first-time tip about the settings: closable, shown once (remembered), opens the settings",
      'id="tipSet"' in _app_src and 'id="tipSetX"' in _app_src and '"bzm.tipSet"' in _app_src and '$("#setBtn").click()' in _app_src)
check("the app window opened from the quick-start window is drawn again by a one-pixel size change (it stayed black until minimized)",
      "def _nudge_paint(u, hwnd)" in _src and "target=_nudge_paint" in _src)
# --- 15.11.2026 review of 2.22: names that exist as they are, sorting, new course, wording ---
_odd = {"double": "הרצאה  עם  רווחים כפולים", "long": "ארוכה " * 15 + "סוף"}
for _k, _n in _odd.items():
    _dd = os.path.join(L.LIB_DIR, "קורס רווחים", _n); os.makedirs(_dd, exist_ok=True)
    open(os.path.join(_dd, _n + ".txt"), "w", encoding="utf-8").write("[09:00:00 | +0:00:01] שלום" + chr(10))
    check("a lecture folder named with a " + _k + " is listed AND opens (not 'transcript not found')",
          any(x[1] == _n for x in L.lecture_dirs()) and L.lecture_from_rel("קורס רווחים/" + _n) == _dd, _n)
check("lecture_from_rel still refuses '..', hidden names and a path out of the library",
      L.lecture_from_rel("../x/y") is None and L.lecture_from_rel("קורס רווחים/..") is None and L.lecture_from_rel("קורס רווחים/.hid") is None
      and L.lecture_from_rel("קורס רווחים/a/b") is None)
os.makedirs(os.path.join(L.LIB_DIR, "פיזיקה  1"), exist_ok=True)
check("a course folder that exists as it is (double space) is the folder used, not a cleaned copy",
      L.course_dir("פיזיקה  1") == os.path.join(L.LIB_DIR, "פיזיקה  1") and L.course_dir("קורס חדש לגמרי") == os.path.join(L.LIB_DIR, "קורס חדש לגמרי"))
for _c in ("calculus", "Zoology", "a b c"):
    os.makedirs(os.path.join(L.LIB_DIR, _c), exist_ok=True)
_names = L.course_names()
check("courses sort without regard to capitals (a small letter does not fall after every capital)",
      [x for x in _names if x in ("a b c", "calculus", "Zoology")] == ["a b c", "calculus", "Zoology"], _names)
_r1 = L.APP.command({"action": "new_course", "name": "קורס חדש א"})
_r2 = L.APP.command({"action": "new_course", "name": "קורס חדש א"}); _r3 = L.APP.command({"action": "new_course", "name": "CON"})
check("a new course says when it already existed, and when its name was changed",
      _r1.get("ok") and not _r1.get("existed") and _r2.get("existed") and _r3.get("renamed") and _r3.get("course") == "CON_", (_r1, _r2, _r3))
_srcs = [_parts.source()] + [open(os.path.join(L.SCRIPT_DIR, f), encoding="utf-8").read() for f in ("app.html", "ask.js", "mini.html", "quick.html")]
check("no message points to a 'gear' or an 'API key' setting that does not exist (it is Settings, then 'מפתח')",
      not any("גלגל השיניים" in x or "מפתח API" in x for x in _srcs) and "בהגדרות ← מפתח" in _srcs[0], "")
_internals = os.path.join(os.path.dirname(L.SCRIPT_DIR), "..", "docs", "internals.md")
check("docs/internals.md claim: the secret file is readable by the same Windows user (honest wording in the docs)",
      "same Windows user" in open(_internals, encoding="utf-8").read() if os.path.exists(_internals) else True)

# --- 15.11.2026, a real run with the lecture of Dvir Ross: slides of YouTube, quiet sound, a star in a YouTube lecture ---
_marks = chr(0x202b), chr(0x202c)
check("the title of Hevanti's window is recognised with Edge's direction marks around it (YouTube slides were never saved without this)",
      L.is_page_title(_marks[0] + L.PAGE_TITLE + _marks[1]) and L.is_page_title(L.PAGE_TITLE) and L.is_page_title(_marks[0] + L.PAGE_TITLE + " - Edge" + _marks[1])
      and not L.is_page_title(_marks[0] + "Claude" + _marks[1]) and not L.is_page_title(""))
# 18.11.2026, a real run: the page names each screen ("<screen> · הבנתי"), so a YouTube screen ends with the name; it must still be found
check("the title of every screen of the app is recognised (YouTube, home, a lecture), also with Edge's marks and name; other Hevanti windows are not",
      all(L.is_page_title(t) for t in ("סרטון יוטיוב: חשבון אינפיניטסימלי · הבנתי", _marks[0] + "בית · הבנתי" + _marks[1],
                                        "הרצאה 17.11.2026 10:00 · הבנתי - Microsoft​ Edge", "הבנתי · האפליקציה"))
      and not any(L.is_page_title(t) for t in ("הבנתי", "הבנתי · חלון התחלה מהירה", "הבנתי · הנגן", "Claude", "בית", "שיעור בהבנתי")))
_qs = {}
_msgs = [L.quiet_sound_warning(_qs, 0.0006, 10.0, 1000.0 + i) for i in range(6)]
check("quiet sound (0.0006, the level of speech at 6% volume): no word for 40 s, then one warning that names the volume",
      _msgs[:4] == [None] * 4 and _msgs[4] and "עוצמת ההשמעה" in _msgs[4] and _msgs[5] is None, _msgs)
_qs = {}
check("normal speech and real silence never warn",
      all(L.quiet_sound_warning(_qs, lv, 10.0, 2000.0 + i) is None for i in range(30) for lv in (0.03, 0.0)))
_qs = {}
for i in range(4): L.quiet_sound_warning(_qs, 0.0006, 10.0, 3000.0 + i)
L.quiet_sound_warning(_qs, 0.05, 10.0, 3005.0)
check("a loud piece resets the count of quiet seconds", _qs["quiet_s"] == 0.0)
# 13.12.2026: the quiet sound is said in the floating window and the live screen too, like muted speakers: on after 45 s of it,
# kept through a pause (no sound), off when a piece comes at a normal volume; the black window's 3 minutes do not hide it
_qs = {}
_on = []
for i in range(5):
    L.quiet_sound_warning(_qs, 0.0006, 10.0, 4000.0 + i)
    _on.append(L.quiet_sound_shown(_qs, 0.0006))
check("quiet sound: the notice shows only after 45 s", _on == [False, False, False, False, True], _on)
L.quiet_sound_warning(_qs, 0.0, 10.0, 4010.0)
check("a pause (no sound) does not hide the quiet notice", L.quiet_sound_shown(_qs, 0.0) is True)
L.quiet_sound_warning(_qs, 0.03, 10.0, 4020.0)
check("a piece at a normal volume hides it", L.quiet_sound_shown(_qs, 0.03) is False)
for i in range(5):
    L.quiet_sound_warning(_qs, 0.0006, 10.0, 4030.0 + i)   # (within 3 minutes of the black window's warning: no text there)
check("quiet again within 3 minutes: the black window is silent, the notice still comes back", L.quiet_sound_shown(_qs, 0.0006) is True)
_live = L.LiveNow("x.txt", L.datetime.datetime.now())
_live.info["quiet_warn"] = L.QUIET_NOTICE
_old_live, L.APP.live = L.APP.live, _live
_r = L.APP.command({"action": "quiet_dismiss"})
L.APP.live = _old_live
check("the X on the quiet notice hides it until the end of the lecture (quiet_off stays)",
      _r.get("ok") is True and _live.info.get("quiet_warn") is None and _live.info.get("quiet_off") is True, (_r, _live.info))
check("quiet_dismiss with no lecture running is harmless", L.APP.command({"action": "quiet_dismiss"}).get("ok") is True)
check("the notice is short and says to raise the volume", "שקט מאוד" in L.QUIET_NOTICE and "להגביר" in L.QUIET_NOTICE and len(L.QUIET_NOTICE) < 120)
# 7.12.2026: the warning showed at an ordinary YouTube volume - the pauses of a lecture pulled a piece's average down. The level is the
# loudest half-seconds of the piece now: speech with long pauses at a normal level is not "quiet", speech at 6% volume still is
np = L.np
_sr = 16000
_burst = lambda amp: np.concatenate([np.sin(np.linspace(0, 400 * np.pi, _sr * 2)).astype(np.float32) * amp, np.zeros(_sr * 3, np.float32)])
_talk = np.concatenate([_burst(0.012)] * 2)   # 2 s of speech, 3 s of pause, twice: the average is low, the speech is not
check("a piece of normal speech with long pauses: its average looks quiet, its level (loudest half-seconds) does not",
      L.rms(_talk) < 0.006 and L.loud_level(_talk, _sr) > 3 * L.QUIET_RMS, (L.rms(_talk), L.loud_level(_talk, _sr)))
_low = np.concatenate([_burst(0.0012)] * 2)
check("the same speech at about 6% volume is still quiet, and not silence", L.SILENCE_RMS * 0.1 < L.loud_level(_low, _sr) < L.QUIET_RMS, L.loud_level(_low, _sr))
check("a piece shorter than a second is measured as a whole", abs(L.loud_level(_talk[:_sr // 2], _sr) - L.rms(_talk[:_sr // 2])) < 1e-9)
check("speech at 6% volume (0.0006) is not skipped as silence any more", 0.0006 >= L.SILENCE_RMS and 0.0 < L.SILENCE_RMS)
_yp = L.yt_mark(76.8, "חשוב")
check("a star in a YouTube lecture: a line at the video's own time, in the form the course page lists",
      _yp == (76, "[00:01:16] [סימון: חשוב]", "[סימון: חשוב]") and L.yt_mark(None, "חשוב")[0] == 0 and L.yt_mark(-5, "חשוב")[0] == 0, _yp)
_ml = L.REC_LINE.match(_yp[1])
check("... and that line is read back as a mark (a note) by the lecture page", bool(_ml) and _ml.group(4) == "[סימון: חשוב]")

# ---- the saved questions and answers of a lecture, read back for the "after the lecture" page (16.11.2026)
_qc = "קורס שאלות שמורות"
L.create_course(_qc)
_qd = os.path.join(L.course_dir(_qc), "הרצאה 1")
os.makedirs(_qd, exist_ok=True)
open(L.lecture_txt(_qd), "w", encoding="utf-8").write("# תמלול\n")
check("saved Q&A: none yet", L.lecture_qa(L.lib_rel(_qd)) == [])
open(os.path.join(_qd, L.QA_NAME), "w", encoding="utf-8").write(
    "## 16.11 12:30 · 0:41:32\n**שאלה:** מה זה?\n\nתשובה א\nשורה 2\n\n## 16.11 12:40\n**שאלה:** עוד?\n\nתשובה ב\n\n")
_qa = L.lecture_qa(L.lib_rel(_qd))
check("saved Q&A: newest first, with the time of day and the moment, and a multi-line answer",
      [x["q"] for x in _qa] == ["עוד?", "מה זה?"] and _qa[1]["at"] == "0:41:32" and _qa[1]["a"] == "תשובה א\nשורה 2" and _qa[0]["at"] == "", _qa)
check("saved Q&A: a name outside the library gives nothing", L.lecture_qa("../x/y") == [])

# the home page counts the marks of every lecture (17.11.2026): in the transcript of a live lecture, and beside a recording
_md = os.path.join(L.LIB_DIR, "קורס סימונים", "2026-11-17 10-00 הרצאה")
os.makedirs(_md, exist_ok=True)
with open(os.path.join(_md, "2026-11-17 10-00 הרצאה.txt"), "w", encoding="utf-8") as _f:
    _f.write("# תמלול הרצאה (עברית) - התחלה 2026-11-17 10:00\n[10:01:00 | +0:01:00] שלום\n[10:01:30 | +0:01:30] [סימון: חשוב]\n"
             "[10:02:00 | +0:02:00] עוד\n[10:02:10 | +0:02:10] [סימון: חשוב]\n")
_me = [e for e in L.library() if e["course"] == "קורס סימונים"]
check("library: the marks of a live lecture are counted, and the last mark still counts for the length",
      len(_me) == 1 and _me[0]["marks"] == 2 and _me[0]["length"].endswith("2:10"), _me)
with open(os.path.join(_md, L.MARKS_NAME), "w", encoding="utf-8") as _f:
    json.dump({"marks": [{"t": 5, "kind": "חשוב"}]}, _f)
_me = [e for e in L.library() if e["course"] == "קורס סימונים"]
check("library: the marks kept beside a recording are added (and not cached with the transcript)", _me and _me[0]["marks"] == 3, _me)

# "התחלת הרצאה" at home: the app steps aside only once the quick-start window has drawn its page (19.11.2026, a real run: a blank window)
L.QUICK_READY.set()
_q_env = os.environ.pop("BZM_NO_BROWSER", None)
_q_open, _q_min = L.open_app_window, L._minimize_app_then_front_quick
try:
    L.APP.url = L.APP.url or "http://127.0.0.1:1/"
    L.open_app_window = lambda *a, **k: True
    L._minimize_app_then_front_quick = lambda: None
    L.APP.command({"action": "quick_new", "minimize_app": True})
    check("quick_new: a new quick-start window is asked for, so 'it has drawn its page' starts again from no", not L.QUICK_READY.is_set())
    check("quick_ready: the quick-start window says it has drawn its page", L.APP.command({"action": "quick_ready"}).get("ok") and L.QUICK_READY.is_set())
finally:
    L.open_app_window, L._minimize_app_then_front_quick = _q_open, _q_min
    if _q_env is not None:
        os.environ["BZM_NO_BROWSER"] = _q_env
_qsrc = _parts.source()
_qfn = _qsrc[_qsrc.index("def _minimize_app_then_front_quick"):]
_qfn = _qfn[:_qfn.index("\ndef ")]
check("the app steps aside after the quick-start window is ready (with a limit), not as soon as the window exists",
      "QUICK_READY.wait(QUICK_READY_WAIT_S)" in _qfn and _qfn.index("QUICK_READY.wait") < _qfn.index("minimize_app_window()") and 2 <= L.QUICK_READY_WAIT_S <= 6)
_quick = open(os.path.join(L.SCRIPT_DIR, "quick.html"), encoding="utf-8").read()
check("quick.html says it is ready after it has drawn its page (two animation frames)", 'requestAnimationFrame(() => requestAnimationFrame(() => { post({action: "quick_ready"})' in _quick)

# "לאפליקציה" in the small window, mid-lecture: the app goes to the screen of the lecture that runs (the server knows which)
_o2, _env2 = [], os.environ.pop("BZM_NO_BROWSER", None)
_s_show2, _s_open2, _s_sess = L.show_open_app_window, L.open_app_window, L.APP.session
try:
    L.APP.url = L.APP.url or "http://127.0.0.1:1/"
    L.show_open_app_window, L.open_app_window = (lambda: True), (lambda *a, **k: _o2.append(a) or True)
    _live, _yt, _rec = L.Session("live", "he"), L.Session("live", "he"), L.Session("rec", "he")
    _yt.yt = {"id": "x", "url": "u", "start": 0}
    _done = L.Session("live", "he")
    _done.done = True
    for _sess, _view in ((_live, "live"), (_yt, "yt"), (_rec, "player"), (_done, "home"), (None, "home")):
        L.APP.session = _sess
        _n = L.APP.go["n"]
        _r = L.APP.command({"action": "show_app"})
        check(f"show_app with the app open and {_view!r} running: the open window is used and asked for that screen",
              _r.get("reused") and L.APP.go == {"view": _view, "n": _n + 1} and not _o2, (_view, _r, L.APP.go))
    L.show_open_app_window = lambda: False
    for _sess, _tail in ((_live, "#live"), (_yt, "#yt"), (_rec, "/player"), (None, "")):
        L.APP.session = _sess
        _o2.clear()
        _r = L.APP.command({"action": "show_app"})
        check(f"show_app with no app window: one opens, at {_tail or 'home'!r}", _r.get("opened") and not _r.get("reused") and len(_o2) == 1 and
              ((_tail and _o2[0][0].endswith(_tail)) or (_tail == "" and "#" not in _o2[0][0] and "/player" not in _o2[0][0])), (_r, _o2))
finally:
    L.show_open_app_window, L.open_app_window, L.APP.session = _s_show2, _s_open2, _s_sess
    if _env2 is not None:
        os.environ["BZM_NO_BROWSER"] = _env2

# "הדבקת מפתח" with the app already open: the open window is shown and asked for the settings; no second window is opened
_opened, _env = [], os.environ.pop("BZM_NO_BROWSER", None)
_s_show, _s_open = L.show_open_app_window, L.open_app_window
try:
    L.APP.url = L.APP.url or "http://127.0.0.1:1/"
    L.show_open_app_window, L.open_app_window = (lambda: True), (lambda *a, **k: _opened.append(a) or True)
    _n0 = L.APP.go["n"]
    _r = L.APP.command({"action": "open_settings"})
    check("open_settings with the app open: the open window is used, nothing new opens, and the page is asked for the settings",
          _r.get("reused") and not _opened and L.APP.go == {"view": "settings", "n": _n0 + 1} and L.APP.state()["go"]["n"] == _n0 + 1, (_r, _opened, L.APP.go))
    # "open the app" in the quick-start window: the same (it opened another app window every time)
    L.show_open_app_window = lambda: True
    _opened.clear()
    _n1 = L.APP.go["n"]
    _r = L.APP.command({"action": "quick_open_app", "view": "rec"})
    check("quick_open_app with the app open: the open window is used, it is asked for the recording box, and nothing new opens",
          _r.get("reused") and not _opened and L.APP.go == {"view": "rec", "n": _n1 + 1}, (_r, _opened, L.APP.go))
    _r = L.APP.command({"action": "quick_open_app"})
    check("...and without a view: the home screen", _r.get("reused") and L.APP.go["view"] == "home" and L.APP.go["n"] == _n1 + 2, (_r, L.APP.go))
    L.show_open_app_window = lambda: False
    _r = L.APP.command({"action": "quick_open_app", "view": "rec"})
    check("quick_open_app with no app window: one opens, at the recording box", _r.get("opened") and not _r.get("reused") and len(_opened) == 1 and _opened[0][0].endswith("#rec"), (_r, _opened))
    # ...and the quick window goes FIRST, then the app comes (9.12.2026, Roei: the app opened behind a quick window that was still there)
    _order, _s_close, _s_hide, _s_born, _s_isopen = [], L.close_quick_window, L.hide_quick_window, L._hide_quick_when_app_born, L.app_window_is_open
    L.close_quick_window = lambda: _order.append("close") or True
    L.hide_quick_window = lambda: _order.append("hide") or True
    L._hide_quick_when_app_born = lambda before, **k: _order.append("hide when born")
    _s_open_q = L.open_app_window
    try:
        L.open_app_window = lambda *a, **k: _order.append("open") or True
        L.app_window_is_open = lambda: False
        L.APP.command({"action": "quick_open_app"})
        time.sleep(0.2)
        check("quick_open_app with no app window: the app is opened, and the quick window waits for the app's window to be born (not for its page)",
              _order == ["open", "hide when born"], _order)
        _order.clear()
        L.app_window_is_open = lambda: True
        L.show_open_app_window = lambda: _order.append("show") or True
        L.APP.command({"action": "quick_open_app"})
        check("...and with the app open: the quick window is hidden before the app is brought up", _order == ["hide", "show", "close"], _order)
        L.show_open_app_window = lambda: False
    finally:
        L.close_quick_window, L.hide_quick_window, L.open_app_window = _s_close, _s_hide, _s_open_q
        L._hide_quick_when_app_born, L.app_window_is_open = _s_born, _s_isopen
    # the wait itself: the quick window goes when a new window of the app appears (its address or its page title), not for the small window's
    _order.clear()
    _wins = {1: "הבנתי · חלון התחלה מהירה"}
    _s_cw, _s_u = L._chrome_windows, L._mini_user32
    L._chrome_windows, L._mini_user32 = (lambda u: dict(_wins)), (lambda: object())
    _mine = lambda: threading.current_thread() is _t   # (only this wait counts: a wait started by an earlier step may end now on a slow runner and call these too)
    L.hide_quick_window, L.close_quick_window = (lambda: _mine() and _order.append("hide") or True), (lambda: _mine() and _order.append("close") or True)
    _t = None
    try:
        _osn = L.os.name
        _t = threading.Thread(target=L._hide_quick_when_app_born, args=({1},), kwargs={"wait": 3, "poll": 0.02}); _t0 = time.monotonic(); _t.start()
        time.sleep(0.15); _wins[2] = "127.0.0.1:8765/mini?x"   # the small window's browser: not the app
        time.sleep(0.15); _early = list(_order)
        _wins[3] = "127.0.0.1:8765/?bzm=x"; _t.join(2)
        check("the quick window waits for the app's new window, ignores the small window's, and then is hidden and closed",
              (os.name != "nt") or (not _early and _order == ["hide", "close"]), (_early, _order, round(time.monotonic() - _t0, 2)))   # (no time limit: a slow CI runner went past one)
    finally:
        L._chrome_windows, L._mini_user32, L.hide_quick_window, L.close_quick_window = _s_cw, _s_u, _s_hide, _s_close
    check("hide_quick_window is a no-op off Windows", os.name == "nt" or L.hide_quick_window() is False)
    _opened.clear()
    _r = L.APP.command({"action": "open_settings"})
    check("open_settings with no app window: one opens, on the settings", _r.get("opened") and len(_opened) == 1 and "settings" in _opened[0][0] and not _r.get("reused"), (_r, _opened))
finally:
    L.show_open_app_window, L.open_app_window = _s_show, _s_open
    if _env is not None:
        os.environ["BZM_NO_BROWSER"] = _env

# --- no lecture starts before its transcription model is on the computer (Hebrew needs the Hebrew one, English the English one)
_disk, _dl, _started = {"he": False, "en": False}, [], []
_o_disk, _o_dl, _o_start = L.model_on_disk, L.model_download, L.APP.start
L.model_on_disk = lambda lang: _disk[L.model_lang(lang)]
L.model_download = lambda lang: (_dl.append(L.model_lang(lang)), L.model_set(lang, "downloading"))
L.APP.start = lambda *a, **k: _started.append(a)
try:
    for _l in ("he", "en"):
        L.model_set(_l, "unknown")
    _r = L.APP.command({"action": "start_live", "lang": "he", "course": ""})
    check("no Hebrew model: a Hebrew lecture does not start, and the download begins", _r.get("ok") is False and _r.get("model_missing") == "he" and not _started and _dl == ["he"], (_r, _started, _dl))
    _r = L.APP.command({"action": "start_live", "lang": "he", "course": ""})
    check("...a second press while it downloads starts nothing and does not start a second download", _r.get("model_missing") == "he" and not _started and _dl == ["he"], (_r, _dl))
    _disk["he"] = True
    L.model_set("he", "ready")
    _r = L.APP.command({"action": "start_live", "lang": "en", "course": ""})
    check("the Hebrew model is here, the English one is not: English does not start", _r.get("model_missing") == "en" and not _started, (_r, _started))
    _r = L.APP.command({"action": "start_live", "lang": "he", "course": ""})
    check("the Hebrew model is here: a Hebrew lecture starts", _r.get("ok") is True and len(_started) == 1, (_r, _started))
    _r = L.APP.command({"action": "start_recording", "source": "x.mp4", "lang": "en"})
    check("a recording in English needs the English model too", _r.get("model_missing") == "en" and len(_started) == 1, (_r, _started))
    _r = L.APP.command({"action": "start_youtube", "url": "https://youtu.be/F1_uOZeYLVE", "lang": "en"})
    check("...and so does a YouTube lecture", _r.get("model_missing") == "en" and len(_started) == 1, (_r, _started))
    _pub = L.model_public("37%")
    check("the pages are told each language's state and the progress", _pub["he"]["state"] == "ready" and _pub["en"]["state"] == "downloading" and _pub["en"]["msg"] == "37%", _pub)
    check("/api/app carries the models", set(L.APP.state().get("models", {})) == {"he", "en"})
finally:
    L.model_on_disk, L.model_download, L.APP.start = _o_disk, _o_dl, _o_start
    for _l in ("he", "en"):
        L.model_set(_l, "unknown")

# the run log (developer only): nothing is written unless HEVANTI_RUN_LOG=1; with it, the printed lines go to run_log.txt, scrubbed
import tempfile as _tf
_d = _tf.mkdtemp()
_old_env = os.environ.get("LOCALAPPDATA")
os.environ["LOCALAPPDATA"] = _d
_rl = os.path.join(_d, "Hevanti", "run_log.txt")
check("run log: on only when HEVANTI_RUN_LOG=1 is set on the computer", L.RUN_LOG_ON is (os.environ.get("HEVANTI_RUN_LOG") == "1"), L.RUN_LOG_ON)
L.RUN_LOG_ON, L._RUN_LOG["path"], L._RUN_LOG["failed"] = False, None, False
L._run_log("שורה ראשונה")
check("run log: off by default, nothing is written for a student", not os.path.exists(_rl))
L.RUN_LOG_ON = True
L._run_log("עצירה: בדיקה AIza" + "A" * 30)
_t = open(_rl, encoding="utf-8").read() if os.path.exists(_rl) else ""
check("run log: on, the line is written, with no key in it", "עצירה: בדיקה" in _t and "AIza" not in _t, _t)
L.RUN_LOG_ON, L._RUN_LOG["path"] = False, None
if _old_env is None:
    os.environ.pop("LOCALAPPDATA", None)
else:
    os.environ["LOCALAPPDATA"] = _old_env

# ---- the length of the pieces on the CPU, the "running late" limit, and the seconds a question is told are missing ----
_lim = lambda *a, **k: L.chunk_limits(*a, **dict(k, env=k.get("env", {})))
check("pieces: a GPU keeps its own limits", _lim(True, "he") == (L.GPU_MIN_CHUNK_S, L.GPU_MAX_CHUNK_S) and _lim(True, "en") == (L.GPU_MIN_CHUNK_S, L.GPU_MAX_CHUNK_S))
check("pieces: CPU, Hebrew, with the quick draft: the long ones, under Whisper's 30 s", _lim(False, "he") == (L.CPU_MIN_CHUNK_S, L.CPU_MAX_CHUNK_S) and L.CPU_MAX_CHUNK_S <= L.WHISPER_WINDOW_S)
check("pieces: CPU, English (no quick draft): the short ones, as before", _lim(False, "en") == (L.MIN_CHUNK_S, L.MAX_CHUNK_S))
check("pieces: CPU, a YouTube video, or no quick draft on this computer: the short ones", _lim(False, "he", yt=True) == (L.MIN_CHUNK_S, L.MAX_CHUNK_S) and _lim(False, "he", quick_draft=False) == (L.MIN_CHUNK_S, L.MAX_CHUNK_S))
check("pieces: the test variables change the CPU limits", _lim(False, "he", env={"LT_CPU_MIN_CHUNK_S": "5", "LT_CPU_MAX_CHUNK_S": "12"}) == (5.0, 12.0))
check("pieces: never over 30 s, the shortest always shorter than the longest, a bad value ignored",
      _lim(False, "he", env={"LT_CPU_MAX_CHUNK_S": "90"})[1] == 30.0 and _lim(False, "he", env={"LT_CPU_MIN_CHUNK_S": "40"})[0] < _lim(False, "he", env={"LT_CPU_MIN_CHUNK_S": "40"})[1]
      and _lim(False, "he", env={"LT_CPU_MAX_CHUNK_S": "x"}) == (L.CPU_MIN_CHUNK_S, L.CPU_MAX_CHUNK_S))
check("running late: a GPU says it over 10 s as before", L.lag_show_s(True, 26) == 10)
check("running late: on the CPU only over the longest piece and a little, so the normal wait for a piece does not show it",
      L.lag_show_s(False, L.CPU_MAX_CHUNK_S) == L.CPU_MAX_CHUNK_S + L.LAG_SHOW_MARGIN_S and L.lag_show_s(False, L.CPU_MAX_CHUNK_S) > 28)
_n = L.LiveNow("תמלול.txt", datetime.datetime.now())
_n.pending_s, _n.block_s, _n.queue_len = 20.0, 0.1, (lambda: 150)
check("waiting seconds: the piece being collected or transcribed and what still waits in the queue", abs(_n.waiting_s() - 35.0) < 1e-6, _n.waiting_s())
check("no quick draft: the note tells Gemini all of the seconds that are missing, with the queue", "35 השניות האחרונות" in _n.missing_note(), _n.missing_note())
_n.quick_on = True
check("the quick draft is running: it holds the piece, so only the sound still in the queue (15 s) is missing", "15 השניות האחרונות" in _n.missing_note(), _n.missing_note())
_n.queue_len = lambda: 0
check("the quick draft is running and the queue is empty: nothing is missing, no note", _n.missing_note() == "")
_n.queue_len = lambda: 150
_n.quick_on, _n.draft = False, "טיוטה"
check("a draft is there: only the queue is missing", "15 השניות האחרונות" in _n.missing_note(), _n.missing_note())
_n.draft, _n.queue_len, _n.pending_s = "", None, 2.0
check("under 3 seconds: no note; a queue that cannot be counted does not break it", _n.missing_note() == "" and _n.waiting_s() == 2.0)
_yn = L.YtNow("תמלול.txt", datetime.datetime.now(), L.YtClock(), "https://www.youtube.com/watch?v=x")
_yn.pending_s = 24.0
check("a YouTube video: the note says too that the last seconds are not transcribed yet (24.12.2026)", "24 השניות האחרונות עוד לא תומלל" in _yn.missing_note(), _yn.missing_note())
_pl, L.APP.live = L.APP.live, _yn
check("...and a question from the floating window carries it", "24 השניות האחרונות עוד לא תומלל" in L.mini_context("מה החיסרון של טופולוגיית כוכב?"))
L.APP.live = _pl
check("the instructions: an answer from general knowledge then does not say 'not from the lecture'",
      "עוד לא תומלל" in L.TUTOR_SYSTEM and L.GENERAL_MARK_LATE in L.TUTOR_SYSTEM and L.GENERAL_MARK_LATE.startswith("מהידע הכללי") and "לא מההרצאה" not in L.GENERAL_MARK_LATE)
_n.lag_show = 33
_p = L.APP.live
L.APP.live = _n
check("/api/live carries the limit for the \"running late\" message", L.live_state(0).get("lag_show") == 33, L.live_state(0).get("lag_show"))
L.APP.live = _p

# ---- laptop test of 12.12.2026 (2.31, a laptop with no graphics card) ----
_ls = {}
_w = [L.lag_warning(_ls, 34.0, 100.0 + i * 10, False, 0, 33) for i in range(3)]
check("one lag jump that comes back within 20 seconds: no 'too slow' warning", _w == [None, None, None] and L.lag_warning(_ls, 9.0, 130.0, False, 0, 33) is None
      and _ls["lag_since"] is None, _w)
_ls = {}
_w = [L.lag_warning(_ls, 40.0, 200.0 + i * 25, False, 0, 33) for i in range(4)]
_said = [x for x in _w if x]
check("a lag that stays over the limit for a minute is said once, and with no NVIDIA card it does not name NVIDIA",
      len(_said) == 1 and "NVIDIA" not in _said[0] and "install_gpu" not in _said[0], _w)
_ls = {}
_w = [L.lag_warning(_ls, 40.0, 200.0 + i * 25, False, 1, 33) for i in range(4)]
check("with an NVIDIA card the warning says how to use it", any(x and "NVIDIA" in x for x in _w), _w)
check("under the CPU's own limit (33 s) nothing is counted", L.lag_warning({}, 32.0, 0.0, False, 0, 33) is None)
_ms = {}
check("speakers muted for a moment: nothing yet", L.silenced_notice(_ms, True, 0.0) is None)
_m = L.silenced_notice(_ms, True, L.SILENCED_WARN_S + 0.1)
check("speakers muted for a few seconds: the floating window says so", bool(_m) and "מושתקים" in _m, _m)
check("the sound is back: the message goes", L.silenced_notice(_ms, False, 20.0) is None and L.silenced_notice(_ms, None, 21.0) is None)

# the sound on its way to the model: one channel, 16,000 samples a second, cut in a pause
_np = L.np
_st = _np.array([[16384, 0], [-16384, -16384], [32767, 32767]], dtype=_np.int16)
check("two channels become one, between -1 and 1", _np.allclose(L.to_mono(_st.tobytes(), 2), [0.25, -0.5, 1.0], atol=1e-3), L.to_mono(_st.tobytes(), 2))
check("...a buffer that was cut in the middle of a pair, and one channel, are fine too", len(L.to_mono(_st.tobytes()[:-2], 2)) == 2 and len(L.to_mono(_st.tobytes(), 1)) == 6)
for _sr in (48000, 44100, 16000):   # (the same tone at each rate: it has to stay the same tone, for the same time)
    _tone = _np.sin(2 * _np.pi * 200 * _np.arange(_sr) / _sr)
    _got, _want = L.resample(_tone, _sr), _np.sin(2 * _np.pi * 200 * _np.arange(16000) / 16000)
    check(f"a second of sound at {_sr} becomes a second at 16000, the same sound", len(_got) == 16000 and _got.dtype == _np.float32 and float(abs(_got - _want).max()) < 0.05, (len(_got), _got.dtype))
_buf = _np.full(10 * 16000, 0.3, dtype=_np.float32)
_buf[int(6.0 * 16000):int(6.6 * 16000)] = 0.0   # (a pause at 6 seconds, and an earlier one that is too early to cut in)
_buf[int(1.0 * 16000):int(1.6 * 16000)] = 0.0
check("a piece is cut inside the pause, not before the shortest piece", 6.0 <= L.find_cut(_buf, 16000, 3, 9) / 16000 <= 6.6, L.find_cut(_buf, 16000, 3, 9) / 16000)
check("...and with no pause in reach, not after the longest", L.find_cut(_buf, 16000, 3, 5) / 16000 <= 5, L.find_cut(_buf, 16000, 3, 5) / 16000)

# is something playing in Windows? a small PowerShell says so every 2 seconds, and run_live reads it all along the lecture
check("what the PowerShell says is read", [L.parse_media_line(x) for x in ("session|chrome.exe|Playing\r\n", "none", "", "session|x")] ==
      [("session", "chrome.exe", "Playing"), ("none", None, None), ("", None, None), ("session", None, None)])
if os.name == "nt":
    import subprocess as _sp
    _where, _seen, _asked, _popen = L.media_status_loop.__globals__, [], [], _sp.Popen   # (where the loop keeps what it was told)

    class _Media:
        def __init__(self, args, **kw):
            _asked.append((args, kw))
            self.stdout = self.lines()

        def lines(self):
            for x in ("session|chrome.exe|Playing", "session|chrome.exe|Paused", "none", "session|vlc|Playing"):
                yield x
                _seen.append(_where["MEDIA_STATUS"])

    _sp.Popen = _Media
    try:
        L.media_status_loop()
    finally:
        _sp.Popen = _popen
    check("what plays in Windows is known all the time: playing, paused, nothing, playing again", _seen == ["Playing", "Paused", None, "Playing"], _seen)
    check("...from one PowerShell, with no window, that is kept to be closed at the end", len(_asked) == 1 and _asked[0][0][0] == "powershell" and _asked[0][1].get("creationflags") == 0x08000000
          and isinstance(_where["MEDIA_PROC"], _Media), _asked)
    _where["MEDIA_PROC"] = _where["MEDIA_STATUS"] = None
_z = np.zeros((300, 400, 4), np.uint8)
check("a black screen (locked) is not a slide", L.empty_frame(_z))
_g = np.full((300, 400, 4), 128, np.uint8); _g[:60] = 240
check("a screen that is mostly the grey of a hidden AI window is not a slide", L.empty_frame(_g))
_d = np.zeros((300, 400, 4), np.uint8); _d[100:130, 40:360] = 255
check("a dark slide with a line of text is still a slide", not L.empty_frame(_d))
from PIL import Image as _PI, ImageDraw as _PD, ImageFont as _PF
_font = os.path.join(HERE, "System", "Program", "fonts", "Assistant-Variable.ttf")
for _size, _txt in ((24, "שאלות?"), (36, "Lecture 3"), (96, "תודה")):   # a dark title slide with one short word: 0.05-0.2% of the screen
    _im = _PI.new("RGB", (1920, 1080)); _PD.Draw(_im).text((800, 500), _txt, fill=(255, 255, 255), font=_PF.truetype(_font, _size))
    check(f"a black slide with only a short title ({_size}px) is still a slide", not L.empty_frame(np.asarray(_im)))
    check(f"... also as the 4-channel picture of a screenshot ({_size}px)", not L.empty_frame(np.ascontiguousarray(np.asarray(_im.convert("RGBA")))))
_n = np.zeros((1080, 1920, 4), np.uint8); _n[5:9, 5:9, :3] = 40; _n[600:720, :, :3] = 128
check("a black screen with a few stray pixels and a grey band (a hidden window) is not a slide", L.empty_frame(_n))
_wb = np.full((300, 400, 4), 250, np.uint8)
check("a white board is still a slide", not L.empty_frame(_wb))
# a picture with nothing clear in it is not sent to Gemini (16.12.2026; the number was measured on 526 real slides, see UNCLEAR_EDGE)
from PIL import ImageFilter as _PFi
_ud = tempfile.mkdtemp()
def _shot(name, im):
    f = os.path.join(_ud, name); im.save(f, quality=90); return f
for _size, _txt in ((36, "Lecture 3"), (96, "תודה")):
    _im = _PI.new("RGB", (1920, 1080)); _PD.Draw(_im).text((800, 500), _txt, fill=(255, 255, 255), font=_PF.truetype(_font, _size))
    check(f"unclear: a sharp dark title slide with one word ({_size}px) is sent", not L.shot_unclear(_shot(f"t{_size}.jpg", _im)))
    check(f"unclear: ...the same slide blurred is not", L.shot_unclear(_shot(f"b{_size}.jpg", _im.filter(_PFi.GaussianBlur(4)))))
_im = _PI.new("RGB", (1920, 1080), (245, 245, 245)); _dr = _PD.Draw(_im)
for _i in range(8):
    _dr.text((200, 120 + _i * 100), "F = ma,  x(t) = x0 + v t  " + str(_i), fill=(20, 20, 20), font=_PF.truetype(_font, 48))
check("unclear: a board of sharp writing is sent", not L.shot_unclear(_shot("board.jpg", _im)))
check("unclear: ...the same board out of focus is not", L.shot_unclear(_shot("board_blur.jpg", _im.filter(_PFi.GaussianBlur(5)))))
check("unclear: a grey screen and a dark one are not sent",
      L.shot_unclear(_shot("grey.jpg", _PI.new("RGB", (1920, 1080), (128, 128, 128)))) and L.shot_unclear(_shot("dark.jpg", _PI.new("RGB", (1920, 1080), (40, 52, 40)))))
# (17.12.2026, a real run) a board in a small player is soft but full of writing: it is sent; a grey window with only the taskbar is not
_im = _PI.new("RGB", (1920, 1080), (225, 228, 230)); _dr = _PD.Draw(_im)
for _i in range(9):
    for _x in (80, 1000):
        _dr.text((_x, 60 + _i * 110), "dy/dx = xy + 3y - 9  " + str(_i), fill=(60, 70, 90), font=_PF.truetype(_font, 40))
_small = _im.resize((766, 431), _PI.LANCZOS).filter(_PFi.GaussianBlur(0.7))
_g = _small.convert("L"); _a = np.asarray(_g, dtype=np.float32)
_lap = np.abs(_a[1:-1, 1:-1] * 4 - _a[:-2, 1:-1] - _a[2:, 1:-1] - _a[1:-1, :-2] - _a[1:-1, 2:])
check("unclear: (the small board is soft by the edge score alone, as in the real run)",
      float(np.partition(_lap.ravel(), -600)[-600:].mean()) < L.UNCLEAR_EDGE)
check("unclear: a board of writing in a small, soft player (766x431) is sent", not L.shot_unclear(_shot("small_board.jpg", _small)))
_gt = _PI.new("RGB", (1920, 1080), (128, 128, 128)); _gd = _PD.Draw(_gt); _gd.rectangle([0, 1032, 1920, 1080], fill=(32, 38, 48))
for _x in range(600, 1300, 40):   # (the taskbar's icons, soft as in the real pictures: their edge score was 76-84)
    _gd.rectangle([_x, 1044, _x + 24, 1068], fill=((_x * 7) % 200 + 40, (_x * 13) % 200 + 40, (_x * 29) % 200 + 40))
_gt.paste(_gt.crop((0, 1020, 1920, 1080)).filter(_PFi.GaussianBlur(0.8)), (0, 1020))
check("unclear: a window painted grey, with only the taskbar under it, is not sent", L.shot_unclear(_shot("grey_taskbar.jpg", _gt)))
check("unclear: a picture it cannot open is not called unclear (it is sent, as before)", L.shot_unclear(os.path.join(_ud, "missing.jpg")) is False)
check("unclear: reading slides skips it, even with 'every slide' on", L.MathReader.worth_sending(L.MathReader(), os.path.join(_ud, "grey.jpg")) is False)
_ss = L.safe_shot
try:
    for _nm, _sent in (("grey.jpg", False), ("board.jpg", True)):
        L.safe_shot = lambda rel, _f=os.path.join(_ud, _nm): _f
        _d = {"img": "x/" + _nm, "context": "[00:00:01] משהו\nהשאלה שלי: מה זה?", "question": "מה זה?"}
        _sent_parts = L.tutor_body(_d)["contents"][-1]["parts"]
        check(f"unclear: a question {'takes' if _sent else 'does not take'} the slide ({_nm}), and the page is told when it does not",
              any("inline_data" in x for x in _sent_parts) == _sent and bool(_d.get("_unclear")) == (not _sent), [list(x) for x in _sent_parts])
finally:
    L.safe_shot = _ss
check("Google AI Studio (the page of the key) is painted grey", L.mask_title("API keys | Google AI Studio - Google Chrome")
      and L.mask_title("Google AI Studio") and not L.mask_title("Studio Ghibli - Wikipedia"))
check("the question's picture is said to be a screenshot Hevanti took, not one the student uploaded", "לא העלה" in L.IMAGE_NOTE)

# a recording whose player was left is listed at home again at once (laptop test 12.12.2026)
import types as _ty
_rd = os.path.join(L.LIB_DIR, C, "הקלטה שיצאו ממנה"); os.makedirs(_rd, exist_ok=True)
with open(L.lecture_txt(_rd), "w", encoding="utf-8") as _f:
    _f.write("# תמלול הקלטה (עברית) - x\n[00:00:01] שלום\n")
_ps, _pr = L.APP.session, L.APP.rec
L.APP.session = _ty.SimpleNamespace(kind="rec", done=False, transcript=L.lecture_txt(_rd), detached=False)
L.APP.rec = _ty.SimpleNamespace(left_at=None)
_run = lambda: [e["running"] for e in L.library() if e["f"].endswith("הקלטה שיצאו ממנה")]
check("a recording open in the player is 'running' (home shows 'למסך ההרצאה', not the card)", _run() == [True], _run())
L.APP.rec.left_at = time.time()
check("the player was left: the recording is not 'running' any more, so home lists it", _run() == [False], _run())
L.APP.rec.left_at, L.APP.session.detached = None, True
check("transcribing in the background after the player was left: also listed at home", _run() == [False], _run())
L.APP.session, L.APP.rec = _ps, _pr

# a model download that stopped half way says where it stopped (laptop test 12.12.2026)
import json as _js, tempfile as _tf
_md0 = L.MODEL_DIR
L.MODEL_DIR = _tf.mkdtemp()
_fd = os.path.join(L.MODEL_DIR, "fast", L._repo_of(L.model_name("he")).replace("/", "__")); os.makedirs(_fd)
with open(os.path.join(_fd, "model.bin.progress.json"), "w") as _f:
    _js.dump({"size": 1000, "chunk": 100, "done": [0], "part": {"3": 30}}, _f)
check("a stopped download: the part on the disk, in whole percent", L.partial_download_pct(L.model_name("he")) == 13 and L.partial_download_pct(L.model_name("en")) == 0)
_st0 = L.MODEL_DL["he"]["state"]
L.MODEL_DL["he"]["state"] = "missing"
check("/api/app says it to the pages ('partial')", L.model_public()["he"].get("partial") == 13, L.model_public()["he"])
L.MODEL_DL["he"]["state"], L.MODEL_DIR = _st0, _md0

# the helper that closes the small windows' browsers when Hevanti ends, however it ends (laptop test 12.12.2026: X left 8 Edge processes)
if os.name == "nt":
    import subprocess as _sp
    _out = os.path.join(TMP, "watch-fired.txt")
    _dummy = _sp.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    _w = _sp.Popen([sys.executable, "-I", "-S", "-c", L.CLOSE_WATCH_CODE, str(_dummy.pid), f"Set-Content -Path '{_out}' -Value x"],
                   creationflags=0x08000000 | 0x00000008 | 0x00000200)
    time.sleep(2)
    _early = os.path.exists(_out)
    _dummy.kill()
    for _ in range(40):
        if os.path.exists(_out):
            break
        time.sleep(0.5)
    check("the close watch waits while Hevanti runs, and cleans up once it is gone (killed, as with X)", not _early and os.path.exists(_out))
    try:
        _w.wait(20)
    except Exception:
        _w.kill()
check("the close watch cleans only Hevanti's own profiles (the floating window, the quick-start window)",
      all(x in L._profile_kill_script([L.quick_profile_dir(), L.mini_profile_dir()]) for x in ("quick-profile", "mini-profile")))

# the browser's own writing suggestions (Edge's text prediction, grey text inside the box) are off on every page (14.12.2026)
for _pg in ("app.html", "mini.html", "quick.html", "player.html"):
    _top = open(os.path.join(HERE, "System", "Program", _pg), encoding="utf-8").read()[:400]
    check("%s: writingsuggestions=\"false\" on <html> (inherited by every box on the page)" % _pg, __import__("re").search(r'<html[^>]*\swritingsuggestions="false"', _top) is not None)
check("the ask box asks for no list of earlier entries (autocomplete off)", 'ta.autocomplete = "off"' in open(os.path.join(HERE, "System", "Program", "ask.js"), encoding="utf-8").read())

# a mock exam and a formula sheet are not part of Hevanti, so nothing speaks of them (Roei, 24.12.2026; the version history is history)
for _f in [("System", "Program", x) for x in ("app.html", "mini.html", "ask.js", "live_transcribe.py", "hevanti_mcp.py", *(n + ".py" for n in _parts.names()))] + [
        ("README.md",), ("README.txt",), ("PRODUCT.md",), ("site", "index.html")]:
    _t = open(os.path.join(HERE, *_f), encoding="utf-8").read()
    check("%s: no mock exam and no formula sheet" % "/".join(_f), not any(x in _t for x in ("מבחן דמה", "דף נוסחאות", "mock exam", "MOCK EXAM", "formula sheet")))

# a limit is stated as it is, never "as of today" (Roei, 24.12.2026)
for _f in [("System", "Program", x) for x in ("app.html", "mini.html", "quick.html", "player.html", "ask.js", "live_transcribe.py", *(n + ".py" for n in _parts.names()))] + [
        ("System", "VERSION.txt"), ("README.md",), ("README.txt",), ("PRIVACY.md",), ("TERMS.md",), ("site", "index.html")]:
    check("%s: no 'נכון להיום'" % "/".join(_f), "נכון להיום" not in open(os.path.join(HERE, *_f), encoding="utf-8").read())

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)