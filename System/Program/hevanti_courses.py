# -*- coding: utf-8 -*-
# הבנתי (Hevanti) - lectures, transcribed live or from a recording
# Copyright (c) 2026 Hevanti. MIT License, see LICENSE.txt
"""A part of live_transcribe.py (the rules for a part: docs/internals.md): the library, "הקורסים שלי" - a folder per course, a folder per lecture. Names that
Windows takes, what is in the library and nothing outside it, moving and deleting a lecture whole, the glossary of a course and the file of its syllabus."""
import json
import os
import re
import time

from hevanti_base import GLOSSARY_NAME, LIB_DIR, LOCAL_DIR, MAC, NO_COURSE, save_error, save_error_text, SCRIPT_DIR, STATE_NAME, VIDEO_DIR

# ---------- "הקורסים שלי": a folder per course, a folder per lecture ----------
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def clean_name(name, fallback=""):
    """A course or lecture name that is safe as a Windows folder name (no / \\ : * ? " < > |, no '..')."""
    n = str(name or "").replace('"', "״").replace(":", " - ")   # (a name like חדו"א keeps its gershayim; a colon becomes " - ")
    n = re.sub(r'[\\/*?<>|\x00-\x1f]', " ", n)
    n = " ".join(n.split()).strip(" .")[:80].strip(" .")
    if n.upper() in _RESERVED:
        n += "_"
    return n or fallback


def course_dir(course):
    raw = str(course or "")
    plain = raw and raw == raw.strip() and not raw.startswith(".") and all(ord(ch) >= 32 and ch not in '/:*?"<>|' + chr(92) for ch in raw)
    if plain and os.path.isdir(os.path.join(LIB_DIR, raw)):
        return os.path.join(LIB_DIR, raw)   # (a folder that exists as it is - a double space, 90 characters, from Explorer - keeps its name)
    return os.path.join(LIB_DIR, clean_name(course, NO_COURSE))


def lecture_dir(course, name):
    return os.path.join(course_dir(course), clean_name(name, "הרצאה"))


def read_held(path):
    """The text of a file, or "" when there is none. One that is held for a moment (an antivirus, OneDrive) is tried again, as run_live's write_line
    does; still held: OSError."""
    for attempt in range(5):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                return f.read()
        except FileNotFoundError:
            return ""
        except OSError:
            if attempt == 4:
                raise
            time.sleep(0.4)


def _remove_quietly(*paths):
    for p in paths:
        try:
            os.remove(p)
        except OSError:
            pass


def append_whole(path, lines):
    """Add lines to a text file, all of them or none: when it fails half way (a full disk), the half line is taken off, so trying again does not double it.
    A character that cannot be written (half an emoji in a title that was cut) becomes "?": it must not stop the lines after it."""
    size = os.path.getsize(path) if os.path.isfile(path) else 0
    try:
        with open(path, "a", encoding="utf-8", errors="replace") as f:
            f.write("".join(x + "\n" for x in lines))
    except OSError:
        try:
            if os.path.getsize(path) > size:
                os.truncate(path, size)
        except OSError:
            pass
        raise


def lecture_txt(d):
    return os.path.join(d, os.path.basename(d) + ".txt")


# (the lines of a transcript: a recording's and a video's, "[00:01:16] ...", and a picture's; hevanti_mcp.py has its own copy of the two patterns)
REC_LINE = re.compile(r"\[(\d+):(\d\d):(\d\d)\] (.*)$")
SHOT_RE = re.compile(r"\[צילום מסך: (.+)\]$")


def hms(t):
    t = max(0, int(t))
    return f"{t // 3600:02d}:{t % 3600 // 60:02d}:{t % 60:02d}"


def lib_rel(path):
    return os.path.relpath(path, LIB_DIR).replace(os.sep, "/")


def hide_file(path):
    """Windows: a hidden file (the lecture folder shows only the transcript and the slides)."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(str(path), 0x2)
        except Exception:
            pass
    if MAC:
        MAC.hide_file(path)


def course_names():
    try:
        names = [n for n in os.listdir(LIB_DIR) if not n.startswith(".") and os.path.isdir(os.path.join(LIB_DIR, n))]
    except OSError:
        names = []
    return sorted(names, key=lambda n: (n == NO_COURSE, n.casefold(), n))   # (a small letter does not fall after every capital)


def lecture_dirs():
    """(course, lecture, folder) for every lecture: a folder holding "<its name>.txt"."""
    out = []
    for c in course_names():
        cd = os.path.join(LIB_DIR, c)
        try:
            names = os.listdir(cd)
        except OSError:
            continue
        for n in names:
            d = os.path.join(cd, n)
            if not n.startswith(".") and os.path.isdir(d) and os.path.isfile(lecture_txt(d)):
                out.append((c, n, d))
    return out


def lecture_from_rel(rel):
    """"<course>/<lecture>" from the page -> the lecture folder, only inside "הקורסים שלי"."""
    parts = [x for x in str(rel or "").replace("\\", "/").split("/") if x]
    if len(parts) != 2 or any(x.startswith(".") or x != x.strip() for x in parts):   # (a name that exists as it is - a double space, 90 characters, from Explorer - is opened; ".." and hidden names never)
        return None
    d = os.path.join(LIB_DIR, *parts)
    root = os.path.realpath(LIB_DIR)
    if not os.path.realpath(d).startswith(root + os.sep) or not os.path.isfile(lecture_txt(d)):
        return None
    return d


def move_folder(src, dst):
    """Move a lecture's folder whole, or leave it whole where it is (OSError). Windows does not move a folder with an open file in it, and
    shutil.move then copies it and deletes the old one file by file, up to the open one. A file held for a moment (an antivirus, OneDrive)
    is waited for."""
    import errno
    import shutil
    if os.path.exists(dst):
        raise FileExistsError(errno.EEXIST, "the folder to move to is there already")

    def rename(a, b):
        for attempt in range(5):
            try:
                os.rename(a, b)
                return
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.4)
    try:
        rename(src, dst)
        return
    except OSError as e:
        if e.errno != errno.EXDEV and os.stat(src).st_dev == os.stat(os.path.dirname(dst)).st_dev:
            raise
    aside = f"{src}.moved-{int(time.time())}"   # another drive: copied, and the old folder goes only once it can be renamed (no file in it is open)
    try:
        shutil.copytree(src, dst, symlinks=True)
        rename(src, aside)
    except OSError:
        shutil.rmtree(dst, ignore_errors=True)
        raise
    shutil.rmtree(aside, ignore_errors=True)


def to_recycle_bin(path):
    """Delete a folder so it can still be restored: the Windows Recycle Bin, or (if that fails / not Windows)
    a copy kept in %LOCALAPPDATA%\\Hevanti\\deleted. Returns "bin", "kept" or "" (failed)."""
    path = os.path.abspath(path)
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class SHFILEOPSTRUCTW(ctypes.Structure):
                _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                            ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                            ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]
            # FO_DELETE, FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
            op = SHFILEOPSTRUCTW(None, 3, path + "\0", None, 0x40 | 0x10 | 0x04 | 0x400, False, None, None)
            r = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
            if r == 0 and not op.fAnyOperationsAborted and not os.path.exists(path):
                return "bin"
        except Exception:
            save_error("recycle bin")
    if MAC:
        try:
            if MAC.to_trash(path):
                return "bin"
        except Exception:
            save_error("trash")
    try:
        keep = os.path.join(LOCAL_DIR, "deleted")
        os.makedirs(keep, exist_ok=True)
        move_folder(path, os.path.join(keep, free_folder(keep, time.strftime("%Y-%m-%d %H-%M ") + os.path.basename(path))))
        return "kept"
    except OSError:
        save_error("delete lecture")
        return ""


def free_folder(parent, name):
    """name, or "name (2)", "name (3)"... - whichever is not taken in parent."""
    for n in range(1, 1000):
        cand = name if n == 1 else f"{name} ({n})"
        if not os.path.exists(os.path.join(parent, cand)):
            return cand
    return name + " " + str(int(time.time()))


def _state_files(folder):
    """The media files a recording's folder points to (from its .state.json), or None when it cannot be read (held by another program,
    damaged): then nobody knows which files it uses."""
    try:
        d = json.loads(read_held(os.path.join(folder, STATE_NAME)))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict):
        return None
    files = [d[k] for k in ("path", "video", "audio") if isinstance(d.get(k), str) and d.get(k)]
    return None if any("\ufffd" in f for f in files) else files   # (a letter that could not be read: the name is wrong)


def lecture_downloads(folder):
    """Files in the videos folder (the ones Hevanti downloaded or received by drag and drop) that this lecture uses.
    A file the student opened from somewhere else is never in the list: it is theirs, not ours to delete."""
    root = os.path.realpath(VIDEO_DIR) + os.sep
    out = []
    for f in _state_files(folder) or []:
        try:
            real = os.path.realpath(f)
        except OSError:
            continue
        if real.startswith(root) and os.path.isfile(real) and real not in out:
            out.append(real)
    return out


def delete_downloads(files, gone):
    """Delete downloaded files that no remaining lecture uses (two lectures can share one file). When a remaining lecture's state file
    cannot be read, nothing is deleted: it may use them. `gone` = folders of the lectures that were just deleted. Returns how many files
    were deleted."""
    if not files:
        return 0
    skip = {os.path.normcase(os.path.abspath(g)) for g in gone}
    keep = set()
    for root, dirs, names in os.walk(LIB_DIR):
        if STATE_NAME in names and os.path.normcase(os.path.abspath(root)) not in skip:
            used = _state_files(root)
            if used is None:
                save_error_text("delete downloads", "a lecture's .state.json could not be read: the downloaded recording of the deleted lecture is kept")
                return 0
            for f in used:
                try:
                    keep.add(os.path.normcase(os.path.realpath(f)))
                except OSError:
                    pass
    n = 0
    for f in files:
        if os.path.normcase(f) in keep:
            continue
        _remove_quietly(f)
        if not os.path.exists(f):
            n += 1
    return n


GLOSSARY_HEAD = ("# מילון המונחים של הקורס: מילה או מונח בכל שורה.\n"
                 "# התמלול משתמש בהם כדי לכתוב נכון מונחים מקצועיים, שמות ומילים באנגלית.\n"
                 "# הכי חשובים למעלה: נכנסים רק בערך 25-30 המונחים הראשונים. שורה שמתחילה ב-# לא נקראת.\n")
# Suggested terms PER COURSE (not per degree): course_terms.json, matched by the course's name - "סטטיקה של גוף
# קשיח" gets the statics list. The student adds each term with one click ("+"); nothing is added by itself.
TERMS_FILE = os.path.join(SCRIPT_DIR, "course_terms.json")
_TERMS_DB = None


def _course_key(text):
    """Compare course names without case, spaces, quotes or punctuation ("מד\"ר" = "מד ר" = "מדר")."""
    return re.sub(r"[\s\"'`\u05f3\u05f4.,:;()\[\]{}\-\u2013\u2014_/\\+&]+", "", str(text or "").lower())


def course_terms_db():
    global _TERMS_DB
    if _TERMS_DB is None:
        try:
            with open(TERMS_FILE, encoding="utf-8") as f:
                _TERMS_DB = [c for c in json.load(f).get("courses", []) if isinstance(c, dict)]
        except (OSError, ValueError):
            _TERMS_DB = []
    return _TERMS_DB


def suggest_terms(name):
    """{"courses": [the lists that fit this course name], "terms": [...]} - the best match, and a second list only
    when another part of the name fits it too ("סטטיקה וחוזק חומרים")."""
    key = _course_key(name)
    found = []
    for c in course_terms_db():
        if any(_course_key(x) and _course_key(x) in key for x in c.get("exclude", [])):
            continue
        hits = [k for k in map(_course_key, c.get("match", [])) if len(k) >= 3 and k in key]
        if hits:
            kw = max(hits, key=len)
            found.append((len(kw), kw, c))
    found.sort(key=lambda x: -x[0])
    picked = []
    for n, kw, c in found:
        if not picked or n == found[0][0] or all(kw not in k and k not in kw for _, k, _c in picked):
            picked.append((n, kw, c))
        if len(picked) == 2:
            break
    terms, seen = [], set()
    for _, _, c in picked:
        for t in c.get("terms", []):
            t = " ".join(str(t).split())[:60]
            if t and t.lower() not in seen:
                seen.add(t.lower())
                terms.append(t)
    return {"courses": [c.get("name", "") for _, _, c in picked], "terms": terms}


def glossary_path(course):
    return os.path.join(course_dir(course), GLOSSARY_NAME)


def read_glossary(course):
    try:
        with open(glossary_path(course), encoding="utf-8", errors="replace") as f:
            return [ln.strip() for ln in f if ln.strip() and not ln.lstrip().startswith("#")]
    except OSError:
        return []


def glossary_text(course):
    try:
        with open(glossary_path(course), encoding="utf-8", errors="replace") as f:
            return "\n".join(ln.rstrip("\n") for ln in f if not ln.lstrip().startswith("#")).strip()
    except OSError:
        return ""


GLOSSARY_MAX = 300


def write_glossary(course, text):
    words = [" ".join(w.split()) for w in re.split(r"[\n;]+", str(text or ""))]   # (a comma stays: f(x,y) is one term)
    seen, kept = set(), []
    for w in words:
        w = w[:60]
        if w and not w.startswith("#") and w.lower() not in seen:   # (Newton / newton / NEWTON are one term)
            seen.add(w.lower())
            kept.append(w)
    write_glossary.dropped = max(0, len(kept) - GLOSSARY_MAX)
    words = kept[:GLOSSARY_MAX]
    os.makedirs(course_dir(course), exist_ok=True)
    tmp = glossary_path(course) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(GLOSSARY_HEAD + "\n".join(words) + ("\n" if words else ""))
    os.replace(tmp, glossary_path(course))
    return words


# ----- the course's syllabus: its files (reading it with Gemini: import_syllabus, in live_transcribe.py) -----
SYLLABUS_NAME = "סילבוס.txt"
SYLLABUS_ORIG = "סילבוס (המקור)"


def syllabus_path(course):
    return os.path.join(course_dir(course), SYLLABUS_NAME)


def read_syllabus(course):
    try:
        with open(syllabus_path(course), encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def syllabus_info(course):
    text = read_syllabus(course)
    orig = ""
    try:
        orig = next((n for n in os.listdir(course_dir(course)) if n.startswith(SYLLABUS_ORIG)), "")
    except OSError:
        pass
    return {"has": bool(text), "chars": len(text), "file": orig}


def delete_syllabus(course):
    cd = course_dir(course)
    try:
        for n in os.listdir(cd):
            if n == SYLLABUS_NAME or n.startswith(SYLLABUS_ORIG):
                _remove_quietly(os.path.join(cd, n))
    except OSError:
        pass
    return {"ok": True}
