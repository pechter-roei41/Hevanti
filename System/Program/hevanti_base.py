# -*- coding: utf-8 -*-
# הבנתי (Hevanti) - lectures, transcribed live or from a recording
# Copyright (c) 2026 Hevanti. MIT License, see LICENSE.txt
"""A part of live_transcribe.py (the rules for a part: docs/internals.md): the settings that do not change while the program runs, its folders and the
library's, what the black window shows, and the error log. The lecture's language and its words (LANG, set_language, set_terms) change, so they
are in live_transcribe.py."""
import datetime
import json
import os
import re
import sys
import threading
import traceback

# What live_transcribe.py gives the parts, which may not import it: the version (for the log and the transcripts), the page that messages and the
# progress line go to, the language of the lecture, and the copy of now_watching.txt in the course's folder.
# They are functions, so what is used is the App, the version and the language of that moment. (NameError: there is no App yet.)
_MAIN = {"version": lambda: "?", "note": lambda text: None, "progress": lambda text: None, "language": lambda: "he", "course_now": lambda text: None}


def connect(version, note, progress, language, course_now):
    _MAIN.update(version=version, note=note, progress=progress, language=language, course_now=course_now)


def program_version():
    """VERSION of live_transcribe.py (it is there because the release is built from it)."""
    return _MAIN["version"]()


def lecture_language():
    """"he" or "en": LANG of live_transcribe.py, which changes from lecture to lecture."""
    return _MAIN["language"]()


def course_now(text):
    """now_watching.txt was written: course_now_write of live_transcribe.py copies it to the course's folder (and from there to the cloud)."""
    _MAIN["course_now"](text)


MAC = None   # on a Mac: hevanti_mac, everything that only a Mac does. On Windows it stays None and nothing below changes
if sys.platform == "darwin" and os.environ.get("BZM_NO_MAC") != "1":   # (BZM_NO_MAC: a test of the code every system shares)
    import hevanti_mac as MAC
    MAC.setup_env()

# ---------------- settings ----------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def _tool_root(d):
    """The tool folder: the script sits in System/Program (2.0), Program (1.3-1.4) or directly in it."""
    if os.path.basename(d).lower() == "program":
        d = os.path.dirname(d)
        if os.path.basename(d).lower() == "system":
            d = os.path.dirname(d)
    return d


HERE = _tool_root(SCRIPT_DIR)
SYSTEM_DIR = os.path.dirname(SCRIPT_DIR) if os.path.basename(os.path.dirname(SCRIPT_DIR)).lower() == "system" else HERE
ERROR_LOG = os.path.join(SYSTEM_DIR, "error_log.txt")
STUCK_LOG = os.path.join(SYSTEM_DIR, "loading_stuck.txt")   # written only when loading the model hangs
LIB_NAME = "הקורסים שלי"
OLD_LIB_NAMES = ("ההרצאות שלי",)   # the folder's name before 16.10.2026 - renamed on the first start
# Installed with Hevanti-Setup.exe (a Python of its own next to System\): the lectures go to Documents\הבנתי,
# not into the program's folder. From the ZIP: next to Hevanti.bat.
INSTALLED = MAC.installed() if MAC else os.path.isfile(os.path.join(HERE, "python", "python.exe"))


def _documents():
    if os.name == "nt":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(520)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:  # CSIDL_PERSONAL
                return buf.value
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def _has_lectures(lib):
    """True when this "הקורסים שלי" folder holds at least one lecture (or a course folder)."""
    try:
        return any(not n.startswith(".") and os.path.isdir(os.path.join(lib, n)) for n in os.listdir(lib))
    except OSError:
        return False


def _earlier_library():
    """The "הקורסים שלי" (or older "ההרצאות שלי") folder an earlier copy of Hevanti (the ZIP) used, from the AI connector it set up -
    so moving to Hevanti-Setup keeps the student's lectures instead of starting with an empty library."""
    found = []
    homes = [os.environ.get("APPDATA", ""), os.path.join(os.path.expanduser("~"), ".gemini", "config"),
             os.path.join(os.path.expanduser("~"), ".gemini")]
    names = [os.path.join(homes[0], "Claude", "claude_desktop_config.json"),
             os.path.join(homes[1], "mcp_config.json"), os.path.join(homes[2], "settings.json")]
    for p in names:
        try:
            with open(p, encoding="utf-8-sig") as f:
                entry = (json.load(f).get("mcpServers") or {}).get("hevanti") or {}
            args = entry.get("args") or []
            lib = args[args.index("--lib") + 1] if "--lib" in args else ""
        except (OSError, ValueError, AttributeError, IndexError):
            continue
        if lib and os.path.basename(lib.rstrip("\\/")) in (LIB_NAME,) + OLD_LIB_NAMES and _has_lectures(lib):
            found.append(os.path.dirname(lib.rstrip("\\/")))
    return found[0] if found else None


def _data_dir():
    if os.environ.get("BZM_DATA_DIR"):
        return os.environ["BZM_DATA_DIR"]
    if not INSTALLED:
        return HERE
    # Hevanti-Setup: Documents\הבנתי - unless the student already has lectures from the ZIP version: keep using them.
    keep = os.path.join(os.environ.get("LOCALAPPDATA") or HERE, "Hevanti", "data_dir.txt")
    try:
        with open(keep, encoding="utf-8") as f:
            d = f.read().strip()
        if d and os.path.isdir(d):
            return d
    except OSError:
        pass
    d = os.path.join(_documents(), "הבנתי")
    if not any(_has_lectures(os.path.join(d, n)) for n in (LIB_NAME,) + OLD_LIB_NAMES):
        d = _earlier_library() or d
    try:
        os.makedirs(os.path.dirname(keep), exist_ok=True)
        with open(keep, "w", encoding="utf-8") as f:
            f.write(d)
    except OSError:
        pass
    return d


DATA_DIR = _data_dir()


def _lib_dir(data_dir):
    """The courses folder. Its old name "ההרצאות שלי" is renamed to "הקורסים שלי" once; if Windows will not
    rename it (a file open in it, OneDrive busy), the old folder keeps being used and the rename is tried next time."""
    new = os.path.join(data_dir, LIB_NAME)
    if os.path.isdir(new):
        return new
    for old in OLD_LIB_NAMES:
        old = os.path.join(data_dir, old)
        if os.path.isdir(old):
            try:
                os.rename(old, new)
                return new
            except OSError:
                return old
    return new


LIB_DIR = _lib_dir(DATA_DIR)   # <course>/<lecture>/<lecture>.txt + שקופיות/
NO_COURSE = "ללא קורס"
SLIDES_NAME = "שקופיות"
GLOSSARY_NAME = "מילון מונחים.txt"
STATE_NAME = ".state.json"               # a recording's progress and your place, kept in its own folder
PLACE_SAVE_STEP_S = 5   # a place in a recording this far from the one saved is saved again (the next opening goes on from it)
PLACE_SAVE_S = 15       # ...at most this often while it plays (and at once when the player is left or the session ends)
LEAVE_GRACE_S = 5       # the player was left (home, another screen, the window closed) this long ago and did not come back: the recording closes
                        # (a reload of the player comes back within a second). What still transcribes goes on in the background (Session.detached).
PLAYER_SILENT_S = 90    # the player has not reported for this long (it never loaded, or its window was killed with no pagehide): it counts
                        # as left, and the recording closes the same way (10.12.2026: it stayed open for good, with no way back from home).
                        # (a paused player in a hidden window still reports about once a minute: Rec.page_alive)
OUT_DIR = os.path.join(HERE, "transcripts")  # the 1.x layout - moved into LIB_DIR on the first start
# Where the speech models live. Until 2.21 it was C:\Users\Public\whisper_models: an ASCII path (CTranslate2 can fail on a path with
# Hebrew letters), but any user of the computer can write there, so on a shared computer someone could replace the model (audit #26).
# Now: %LOCALAPPDATA%\Hevanti\models, under its short (8.3) name, which is ASCII even for a Hebrew user name. Where Windows has no
# short names, the old folder is kept - and the model is then checked in full at every start (verify_model).
OLD_MODEL_DIR = os.path.join(os.environ.get("PUBLIC", r"C:\Users\Public"), "whisper_models")


def _pick_model_dir():
    if os.environ.get("BZM_MODEL_DIR"):
        return os.environ["BZM_MODEL_DIR"]
    if MAC:
        return MAC.model_dir()
    if os.name != "nt":
        return OLD_MODEL_DIR
    try:
        import ctypes
        long_dir = os.path.join(os.environ.get("LOCALAPPDATA") or "", "Hevanti", "models")
        if not os.environ.get("LOCALAPPDATA"):
            return OLD_MODEL_DIR
        os.makedirs(long_dir, exist_ok=True)
        if long_dir.isascii():
            return long_dir
        buf = ctypes.create_unicode_buffer(1024)
        n = ctypes.windll.kernel32.GetShortPathNameW(long_dir, buf, 1024)
        if 0 < n < 1024 and buf.value.isascii() and os.path.isdir(buf.value):
            return buf.value
    except Exception:
        pass
    return OLD_MODEL_DIR


MODEL_DIR = _pick_model_dir()
MODEL_DIR_SHARED = os.path.normcase(os.path.abspath(MODEL_DIR)) == os.path.normcase(os.path.abspath(OLD_MODEL_DIR))
LOCAL_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or HERE, "Hevanti")
OLD_LOCAL_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or HERE, "BeZmanEmet")  # 1.x
VIDEO_DIR = os.path.join(LOCAL_DIR, "videos")  # downloads: not in the tool folder, which is often synced to the cloud
CACHE_DIR = os.path.join(OLD_LOCAL_DIR, "progress")  # 1.x: unfinished transcriptions (2.0 keeps them in the lecture folder)
SETTINGS_FILE = os.path.join(LOCAL_DIR, "settings.json")
TARGET_SR = 16000
MIN_CHUNK_S = 10     # earliest point to cut a chunk (seconds)
MAX_CHUNK_S = 18     # latest point to cut a chunk
GPU_MIN_CHUNK_S = 15 # on a GPU: longer chunks = more context = better accuracy
GPU_MAX_CHUNK_S = 26 #   (Whisper looks at up to 30 s at once)
WHISPER_WINDOW_S = 30  # Whisper always works on a window of this length: a longer piece is two windows (twice the work), a shorter one still pays for the whole window
# On the CPU, a Hebrew lecture with the quick draft: longer pieces. Measured 22.11.2026 on an i5-1235U (tools/bench_chunks.py, the same 3 minutes,
# the same words written): 10-18 s pieces cost 0.82 seconds of work for each second of lecture, 20-28 s pieces 0.50. (LT_CPU_MIN_CHUNK_S / LT_CPU_MAX_CHUNK_S: for tests.)
CPU_MIN_CHUNK_S = 20
CPU_MAX_CHUNK_S = 28
IDLE_FLUSH_S = float(os.environ.get("LT_IDLE_FLUSH_S") or 4.0)   # no sound at all for this long (the speakers went idle: a paused video, the lecturer stopped and Zoom sends nothing): the piece that is still filling is written now, not when the next sound arrives (found 26.11.2026: the last sentence of an English lecture came a minute late, with a false "late by 60 seconds")
SILENCE_RMS = 0.0002 # chunks quieter than this are skipped (was 0.0015: at 6% playback volume speech is 0.0006 and a whole lecture was skipped, 15.11.2026)
QUIET_RMS = 0.0015   # sound that reaches us but is this quiet (and not silent): the playback volume is probably very low. Measured on the
                     # loudest half-seconds of a piece (`loud_level`), not its average: a lecture's pauses pulled the average of a piece at a normal
                     # volume under the old 0.003 (the warning showed twice at an ordinary YouTube volume, 30.11.2026; estimated with the Windows voice
                     # and pauses on 7.12.2026, not on a real lecture: the real-lecture checklist says to look)
QUIET_WARN_S = 45    # ... for this long: say so (once every 3 minutes)
IDLE_ASK_S = 15 * 60   # a live lecture with no new line (nothing said, no new slide, no ★) for this long, and nothing playing: ask whether to stop
MARK_HOLD_S = 90     # a ★ waits for the line of what was said before it at most this long, then is written anyway
SILENCED_WARN_S = 8  # the speakers muted or at 0% for this long: the floating window says so (laptop test 12.12.2026)
FAST_ON_LAG_S = 10   # on a GPU, falling this far behind -> fast mode (1 option per sentence instead of 5)
FAST_OFF_LAG_S = 4   # caught up for 3 pieces in a row -> back to full accuracy
FAST_MAX_SWITCHES = 2  # after this many slow-downs, stay in fast mode for the rest of the lecture
LAG_WARN_S = 30      # warn when the transcript is this far behind (at most every 2 minutes)
LAG_WARN_HOLD_S = 60  # ... and has stayed behind for this long: one jump that is gone within seconds is not "too slow" (laptop test 12.12.2026)
LAG_SHOW_S = 10      # the floating window says "running late" over this many seconds (on a GPU)
LAG_SHOW_MARGIN_S = 5   # on a CPU: over the longest piece plus this. Whisper writes a piece only when it has heard all of it and worked on it, so a lag of
                        # about half a piece is the normal wait on a CPU that keeps up; it is "late" only when it needs more than a whole piece (decided 22.11.2026)


def lag_warning(state, lag, now, on_gpu, nvidia_cards, limit=None):
    """The black window's "the transcript is behind" warning, or None. Only a lag that stayed over the limit for LAG_WARN_HOLD_S
    (a single jump that came back within seconds said "too slow for this computer" on a laptop that kept up: test of 12.12.2026),
    at most every 2 minutes; NVIDIA is named only when the computer has an NVIDIA card. `state` keeps "lag_since" and "warned_at"."""
    if lag <= (LAG_WARN_S if limit is None else limit):
        state["lag_since"] = None
        return None
    if state.get("lag_since") is None:
        state["lag_since"] = now
    if now - state["lag_since"] < LAG_WARN_HOLD_S or now - state.get("warned_at", 0.0) <= 120:
        return None
    state["warned_at"] = now
    if on_gpu:
        return (f"אזהרה: התמלול מאחר ב-{lag:.0f} שניות כבר יותר מדקה, גם על כרטיס המסך ובמצב מהיר. "
                "כדאי לסגור תוכנות כבדות (משחקים, עריכת וידאו, הרבה לשוניות בדפדפן).")
    msg = f"אזהרה: התמלול מאחר ב-{lag:.0f} שניות כבר יותר מדקה: הוא עובד על המעבד, והמחשב לא עומד בקצב. "
    if nvidia_cards:
        msg += ("יש במחשב כרטיס מסך של NVIDIA: עדכנו את הדרייבר שלו, הפעילו מחדש את המחשב והריצו install_gpu "
                "(בתיקייה System של הבנתי; אם התקנת עם Hevanti-Setup.exe: התקינו אותו מחדש). ")
    return msg + "כדאי לסגור תוכנות כבדות, ובמחשב נייד לחבר למטען."


def lag_show_s(on_gpu, longest_piece_s):
    """Over how many seconds of lag the windows say "running late"."""
    return LAG_SHOW_S if on_gpu else longest_piece_s + LAG_SHOW_MARGIN_S
DRAFTS = os.environ.get("LT_DRAFTS", "1") != "0"  # GPU only: quick draft line while a piece is still being heard
DRAFT_EVERY_S = 3    # refresh the draft this often
DRAFT_MIN_S = 2      # ...once at least this much new audio is waiting
DRAFT_MAX_LOAD = 0.4   # no drafts while the real text alone keeps the GPU busy 40%+ of the time
DRAFT_MAX_SHARE = 0.25  # drafts never take more than a quarter of the time
BATCH = os.environ.get("LT_BATCH", "1") != "0"  # GPU: when behind, transcribe everything waiting in one batch
# Screen snapshots
SCREEN_ENABLED = os.environ.get("LT_SCREENS", "1") != "0"
SCREEN_DIR = os.path.join(HERE, "screenshots")
SCREEN_MONITOR = int(os.environ.get("LT_MONITOR", "1"))  # 1 = main screen
SCREEN_CHECK_S = 3       # look at the screen every 3 s
SCREEN_BIG_FRAC = 0.15   # >=15% of the screen changed = new slide / page
SCREEN_BIG_GAP_S = 5     #   ...save at most every 5 s
SCREEN_SMALL_FRAC = 0.03 # >=3% changed = new writing, small change
SCREEN_SMALL_GAP_S = 30  #   ...save at most every 30 s (avoids saving every frame of a video)
SNAP_GAP_S = 8           # a picture when a question begins: at most this often (see ScreenWatcher.request_snapshot)
YT_SETTLE_S = 1.2       # a video: wait this long after a change before saving (a seek is reported by then)
# ------------------------------------------

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
if os.name == "nt":  # started from the installer's shortcut there is no "chcp 65001": set it here
    try:
        import ctypes as _ct
        _ct.windll.kernel32.SetConsoleOutputCP(65001)
        _ct.windll.kernel32.SetConsoleTitleW("Hevanti - הבנתי")
    except Exception:
        pass


# ---------- Hebrew in the black window ----------
# The Windows console draws every line left-to-right, so Hebrew comes out
# reversed. show() reorders each line for display only (files stay normal),
# wraps it to the window width and aligns it to the right.
_MIRROR = str.maketrans("()[]{}<>", ")(][}{><")
RTL_CONSOLE = os.environ.get("LT_RTL_CONSOLE", "0" if MAC else "1") != "0"   # (the Mac's Terminal puts Hebrew in order by itself)


def _is_rtl(ch):
    return "\u0590" <= ch <= "\u05ff" or "\ufb1d" <= ch <= "\ufb4f"


def _cls(ch):
    if _is_rtl(ch):
        return "R"
    if ch.isalnum():
        return "L"
    return "N"


def visual_rtl(line):
    """Logical -> visual order for one line of mostly-Hebrew text."""
    if not any(_is_rtl(c) for c in line):
        return line
    runs = []  # [cls, text]
    for ch in line:
        c = _cls(ch)
        if runs and runs[-1][0] == c:
            runs[-1][1] += ch
        else:
            runs.append([c, ch])
    # neutrals between two LTR runs stay LTR (10:25:44, x1.5, Ctrl+C), others follow Hebrew
    for i, r in enumerate(runs):
        if r[0] == "N":
            left = runs[i - 1][0] if i > 0 else "R"
            right = runs[i + 1][0] if i + 1 < len(runs) else "R"
            r[0] = "L" if (left == "L" and right == "L") else "R"
    merged = []
    for c, t in runs:
        if merged and merged[-1][0] == c:
            merged[-1][1] += t
        else:
            merged.append([c, t])
    out = []
    for c, t in reversed(merged):
        out.append(t[::-1].translate(_MIRROR) if c == "R" else t)
    return "".join(out)


_CON_LOCK = threading.RLock()  # one writer at a time (draft line + messages from other threads)
_DRAFT_ON = False


def _con_width():
    import shutil
    return max(40, shutil.get_terminal_size((100, 30)).columns - 1)


def draft_clear():
    """Erase the draft line, if one is showing."""
    global _DRAFT_ON
    with _CON_LOCK:
        if _DRAFT_ON:
            w = _con_width()
            sys.stdout.write("\r" + " " * w + "\r")
            sys.stdout.flush()
            _DRAFT_ON = False


def show_draft(text):
    """One line, rewritten in place, with the newest words of what is being said right now."""
    global _DRAFT_ON
    with _CON_LOCK:
        w = _con_width()
        body = " ".join(text.split())
        room = w - len("טיוטה: ") - 1
        if len(body) > room:
            body = "…" + body[-(room - 1):]
        line = "טיוטה: " + body
        vis = visual_rtl(line).rjust(w) if RTL_CONSOLE else line.ljust(w)
        sys.stdout.write("\r" + vis[:w])
        sys.stdout.flush()
        _DRAFT_ON = True


def show_status(text):
    """One line, rewritten in place (progress of a recording, "you are here")."""
    global _DRAFT_ON
    try:
        _MAIN["progress"](text)
    except NameError:
        pass
    with _CON_LOCK:
        w = _con_width()
        line = " ".join(text.split())[:w]
        vis = visual_rtl(line).rjust(w) if RTL_CONSOLE else line.ljust(w)
        sys.stdout.write("\r" + vis[:w])
        sys.stdout.flush()
        _DRAFT_ON = True


# A copy of what the black window prints, for the developer only: it exists only when the environment variable HEVANTI_RUN_LOG=1 is set
# on that computer (a student never has it, so nothing is written for a student). In %LOCALAPPDATA%\Hevanti\run_log.txt, not in the
# library and not in any package; a new run starts a new file (the last one is kept as run_log.old.txt), scrubbed like error_log.txt, and without the user's own folder name and e-mail addresses; capped by RUN_LOG_MAX.
RUN_LOG_ON = os.environ.get("HEVANTI_RUN_LOG") == "1"
_RUN_LOG = {"path": None, "failed": False}
RUN_LOG_MAX = 5_000_000   # bytes


def _run_log(text):
    if not RUN_LOG_ON or _RUN_LOG["failed"]:
        return
    try:
        if _RUN_LOG["path"] is None:
            d = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.dirname(os.path.abspath(__file__)), "Hevanti")
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, "run_log.txt")
            if os.path.exists(path):
                os.replace(path, os.path.join(d, "run_log.old.txt"))
            _RUN_LOG["path"] = path
        stamp = datetime.datetime.now().strftime("%H:%M:%S")
        try:
            if os.path.getsize(_RUN_LOG["path"]) > RUN_LOG_MAX:   # (one long run must not fill the disk: the old copy is replaced)
                os.replace(_RUN_LOG["path"], os.path.splitext(_RUN_LOG["path"])[0] + ".old.txt")
        except OSError:
            pass
        with open(_RUN_LOG["path"], "a", encoding="utf-8") as f:
            f.write(scrub_user(scrub_log(f"{stamp} {text}")) + "\n")
    except Exception:
        _RUN_LOG["failed"] = True   # (a log must never stop the program)


def show(text):
    _run_log(text)
    if text and not set(str(text).strip()) <= {"="}:
        try:
            _MAIN["note"](text)
        except NameError:
            pass  # very early, before the app exists
    with _CON_LOCK:
        draft_clear()
        if not RTL_CONSOLE or not any(_is_rtl(c) for c in text):
            print(text, flush=True)
            return
        import textwrap
        width = _con_width()
        for logical in text.split("\n"):
            for part in (textwrap.wrap(logical, width) or [""]):
                print(visual_rtl(part).rjust(width), flush=True)


def log(msg):
    show(f"[{datetime.datetime.now():%H:%M:%S}] {msg}")


def show_lines(text):
    """Line by line: Hebrew lines in reading order (show), others as they are (tracebacks)."""
    for line in str(text).rstrip("\n").split("\n"):
        if RTL_CONSOLE and any(_is_rtl(c) for c in line):
            show(line)
        else:
            print(line, flush=True)


CLOSE_MSG = "לחיצה על מקש כלשהו תסגור את החלון."


def wait_key(text=CLOSE_MSG):
    """'Press any key to close' in Hebrew (the launcher opens the tool in its own window)."""
    show(text)
    if MAC:
        return MAC.wait_key()
    try:
        import msvcrt
        msvcrt.getch()
    except BaseException:
        pass  # no keyboard (not Windows) or Ctrl+C again - just close


def wait_enter(text):
    """input() prints its prompt raw (reversed Hebrew) - print it with show() instead."""
    show(text)
    try:
        input()
    except Exception:
        pass


ERROR_LOG_MAX = 1_000_000   # bytes: then the log becomes error_log.old.txt (one old copy) and a new one starts - a failure that repeats every few seconds must not fill the disk (audit #23)
_LOG_LOCK = threading.Lock()
_URL_QUERY = re.compile(r"""(https?://[^\s?#"'<>]+)\?[^\s"'<>]*""")
_KEY_LOOKS = re.compile(r"AIza[0-9A-Za-z_\-]{20,}|AQ\.[0-9A-Za-z_\-]{16,}|(?:dpapi|plain):[A-Za-z0-9+/=_\-]{6,}")


def scrub_log(text):
    """What goes into error_log.txt: no key in any form, and no query string of a link (Panopto, Drive and signed links carry tokens there)."""
    text = _KEY_LOOKS.sub("<מפתח הוסר>", str(text))
    return _URL_QUERY.sub(lambda m: m.group(1) + "?…", text)


def scrub_user(text):
    """The user's own folder, user name and e-mail addresses out of a text (the report to copy, the developer run log)."""
    home, user = os.path.expanduser("~"), os.environ.get("USERNAME") or ""
    for a in (home, home.replace("\\", "/")):
        if a and len(a) > 3:
            text = re.sub(re.escape(a), lambda m: "%USERPROFILE%", text, flags=re.I)
    if user:
        text = re.sub(r"(?<![\w])" + re.escape(user) + r"(?![\w])", "<user>", text, flags=re.I)
    return re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "<email>", text)


def append_error_log(block):
    """Add a block to error_log.txt (scrubbed), keeping it under ERROR_LOG_MAX."""
    try:
        with _LOG_LOCK:
            try:
                if os.path.getsize(ERROR_LOG) > ERROR_LOG_MAX:
                    os.replace(ERROR_LOG, os.path.splitext(ERROR_LOG)[0] + ".old.txt")
            except OSError:
                pass
            with open(ERROR_LOG, "a", encoding="utf-8") as f:
                f.write(scrub_log(block))
    except Exception:
        pass


def save_error(context):
    """Add the current exception to error_log.txt (for problems the tool recovers from)."""
    append_error_log(f"\n--- {datetime.datetime.now()} (גרסה {_MAIN['version']()}) {context} ---\n{traceback.format_exc()}")


def save_error_text(context, text):
    """Like save_error, for a problem that is not a Python exception (e.g. what a helper program said)."""
    append_error_log(f"\n--- {datetime.datetime.now()} (גרסה {_MAIN['version']()}) {context} ---\n{str(text)[-4000:]}\n")


_NOTED = set()   # what note_error already wrote in this run


def note_error(context, e=None):
    """Add the current exception (or e, one that was caught before) to error_log.txt with its type and its place in the code only, once in a run for each context. For
    problems nobody saw until now: the text of an error can name the lecture, and a line that repeats pushes the others out of the report."""
    try:
        if context in _NOTED:
            return
        _NOTED.add(context)
        e = e or sys.exc_info()[1]
        place = " > ".join(f"{f.f_code.co_name}:{line}" for f, line in traceback.walk_tb(e.__traceback__))
        append_error_log(f"\n--- {datetime.datetime.now()} (גרסה {_MAIN['version']()}) {context} ---\n{type(e).__name__} ({place})\n")
    except Exception:
        pass   # (a log must never stop what called it, least of all the closing)


def _log_uncaught(kind, exc_type, exc, tb):
    """A thread or the program died of an error nobody caught: it is written to the log (until now it vanished)."""
    if exc_type is not None and issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
        return
    append_error_log(f"\n--- {datetime.datetime.now()} (גרסה {_MAIN['version']()}) {kind} ---\n" + "".join(traceback.format_exception(exc_type, exc, tb)))


def install_crash_log():
    """Errors nobody caught (in the program or in a thread) go to the log too."""
    def hook(t, e, tb):
        _log_uncaught("לא נתפס", t, e, tb)
        sys.__excepthook__(t, e, tb)
    sys.excepthook = hook
    threading.excepthook = lambda a: _log_uncaught(f"חוט {getattr(a.thread, 'name', '')}", a.exc_type, a.exc_value, a.exc_traceback)
