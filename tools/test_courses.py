"""The folders of the courses and the lectures (hevanti_courses.py): names that Windows takes, which folder is a lecture, nothing outside the library,
moving and deleting a lecture whole, the glossary with the terms that are suggested, the syllabus file, and the local folder with the settings and the
downloads. In temporary folders: the Recycle Bin is a made-up one. Any OS (the Recycle Bin and hidden files: Windows):
  python3 tools/test_courses.py"""
import errno
import json
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.realpath(tempfile.mkdtemp())
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), BZM_NO_BROWSER="1")
for x in ("data", "local"):
    os.makedirs(os.path.join(TMP, x))
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:500]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def write(path, text="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def lecture(course, name, state=None):
    d = os.path.join(L.LIB_DIR, course, name)
    write(os.path.join(d, name + ".txt"), "[00:00:01] שלום\n")
    write(os.path.join(d, L.SLIDES_NAME, "a.jpg"))
    if state is not None:
        write(os.path.join(d, L.STATE_NAME), json.dumps(state))
    return d


def files(d):
    return sorted(os.path.relpath(os.path.join(r, f), d).replace(os.sep, "/") for r, _, fs in os.walk(d) for f in fs)


def error(f, *a):
    try:
        f(*a)
    except OSError as e:
        return e
    return None


# ---------------------------------------------------------------- 1. the folders on this computer
local = os.path.join(TMP, "local", "Hevanti")
got = (L.LOCAL_DIR, L.VIDEO_DIR, L.SETTINGS_FILE, L.OLD_LOCAL_DIR, L.CACHE_DIR)
old = os.path.join(TMP, "local", "BeZmanEmet")
check("the settings and the downloads are in the student's local folder, not in the library", got == (
    local, os.path.join(local, "videos"), os.path.join(local, "settings.json"), old, os.path.join(old, "progress")), got)

# ---------------------------------------------------------------- 2. names
for given, want in (("  מבוא   לפיזיקה. ", "מבוא לפיזיקה"), ('חדו"א 2', "חדו״א 2"), ("a/b\\c*?<d>|e", "a b c d e"), ("פרק 1: מבוא", "פרק 1 - מבוא"),
                    ("..", ""), ("CON", "CON_"), ("lpt1", "lpt1_"), ("א" * 200, "א" * 80), (None, "")):
    check(f"a name for a folder: {str(given)[:20]!r}", L.clean_name(given) == want, L.clean_name(given))
check("a name of which nothing is left is given another one", L.clean_name("???", "הרצאה") == "הרצאה" and L.course_dir("...") == os.path.join(L.LIB_DIR, L.NO_COURSE))
odd = [x for x in ("../../בחוץ", "..", "א/ב", "C:\\Windows", "\\\\server\\x", ".hidden", "a\0b") if os.path.dirname(L.course_dir(x)) != L.LIB_DIR]
os.makedirs(os.path.join(L.LIB_DIR, "א", "ב"))
odd += [x for x in ("א/ב", "א\\ב", "../data") if os.path.dirname(L.course_dir(x)) != L.LIB_DIR]
check("the folder of a course is always right in the library, whatever the name (also when there is a folder in that place)", not odd, odd)
check("a lecture's folder, its transcript and its address for the page", L.lecture_dir("קורס", "הרצאה 1") == os.path.join(L.LIB_DIR, "קורס", "הרצאה 1")
      and L.lecture_txt(os.path.join("x", "הרצאה 1")) == os.path.join("x", "הרצאה 1", "הרצאה 1.txt")
      and L.lib_rel(os.path.join(L.LIB_DIR, "קורס", "הרצאה 1")) == "קורס/הרצאה 1")
parent = os.path.join(TMP, "free")
taken = [L.free_folder(parent, "הרצאה")]
for n in ("הרצאה", "הרצאה (2)"):
    os.makedirs(os.path.join(parent, n))
    taken.append(L.free_folder(parent, "הרצאה"))
check("a name that is taken gets a number", taken == ["הרצאה", "הרצאה (2)", "הרצאה (3)"], taken)

# ---------------------------------------------------------------- 3. what is in the library
os.rmdir(os.path.join(L.LIB_DIR, "א", "ב"))
os.rmdir(os.path.join(L.LIB_DIR, "א"))
d1 = lecture("תרמו", "הרצאה 1")
lecture(L.NO_COURSE, "בלי")
lecture("algebra", "l1")
os.makedirs(os.path.join(L.LIB_DIR, "Zoology"))
os.makedirs(os.path.join(L.LIB_DIR, ".hidden"))
write(os.path.join(L.LIB_DIR, "קובץ.txt"))
os.makedirs(os.path.join(L.LIB_DIR, "תרמו", "תיקייה שלי"))
write(os.path.join(L.LIB_DIR, "תרמו", ".old", ".old.txt"))
check("the courses: folders that are not hidden, by name, 'no course' last", L.course_names() == ["algebra", "Zoology", "תרמו", L.NO_COURSE], L.course_names())
got = L.lecture_dirs()
check("the lectures: only a folder with a transcript of its name", got == [("algebra", "l1", os.path.join(L.LIB_DIR, "algebra", "l1")), ("תרמו", "הרצאה 1", d1),
                                                                    (L.NO_COURSE, "בלי", os.path.join(L.LIB_DIR, L.NO_COURSE, "בלי"))], got)
real, L.LIB_DIR = L.LIB_DIR, os.path.join(TMP, "no such folder")
check("no library yet: no courses and no lectures", L.course_names() == [] and L.lecture_dirs() == [])
L.LIB_DIR = real
outside = os.path.join(TMP, "outside")
write(os.path.join(outside, "secret", "secret.txt"))
link = os.path.join(L.LIB_DIR, "תרמו", "secret")
try:
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(os.path.join(outside, "secret"), link)
    else:
        os.symlink(os.path.join(outside, "secret"), link)
    linked = os.path.isfile(os.path.join(link, "secret.txt"))
except OSError:
    linked = False
write(os.path.join(TMP, "data", "x", "x.txt"))
up = "../" + os.path.relpath(os.path.join(TMP, "data", "x"), os.path.dirname(L.LIB_DIR)).replace(os.sep, "/")
got = {a: L.lecture_from_rel(a) for a in ("", None, "תרמו", "תרמו/אין כזאת", "תרמו/.old", "../..", "../x", up, "תרמו/../x", "תרמו/תיקייה שלי", "תרמו/secret")}
check("a link inside the library to a folder outside it was made", linked)
check("an address from the page opens a lecture of the library", L.lecture_from_rel("תרמו/הרצאה 1") == d1 and L.lecture_from_rel("תרמו\\הרצאה 1") == d1)
check("...and nothing else: not outside, not hidden, not through a link", not any(got.values()), got)
os.rmdir(link) if os.name == "nt" else os.remove(link)

# ---------------------------------------------------------------- 4. files that another program holds, a full disk
path = write(os.path.join(TMP, "lines.txt"), "ראשונה\n")
L.append_whole(path, ["שנייה", "חצי \ud83d אימוג'י", "שלישית"])
check("lines are added, and a letter that cannot be written does not stop them", read(path) == "ראשונה\nשנייה\nחצי ? אימוג'י\nשלישית\n", read(path))
before = read(path)


class Full:
    """A disk that fills up in the middle of the writing."""
    def __init__(self, p, mode="r", **k):
        self.f = open(p, mode, **k)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.f.close()

    def write(self, text):
        self.f.write(text[:4])
        self.f.flush()
        raise OSError(28, "No space left on device")


L.open = Full
e = error(L.append_whole, path, ["שורה שנכתבה עד חציה"])
del L.open
check("a disk that fills up in the middle: the half line is taken off, and the caller is told", isinstance(e, OSError) and read(path) == before, (e, read(path)))
real_sleep, waits = L.time.sleep, []
L.time.sleep = waits.append
tries = []


def held(times):
    def f(p, *a, **k):
        tries.append(p)
        if len(tries) <= times:
            raise PermissionError(13, "held")
        return open(p, *a, **k)
    return f


L.open = held(2)
got = L.read_held(path)
n = len(tries)
tries.clear()
L.open = held(99)
e = error(L.read_held, path)
del L.open
L.time.sleep = real_sleep
check("a file that is held for a moment is tried again; held for good: an error, never an empty text", got == before and n == 3 and isinstance(e, PermissionError) and len(tries) == 5, (n, e, len(tries)))
check("...and one that is not there is an empty text", L.read_held(path + ".no") == "")
if os.name == "nt":
    L.hide_file(path)
    check("a file of Hevanti's own is hidden in the lecture's folder", os.stat(path).st_file_attributes & 2 == 2, os.stat(path).st_file_attributes)

# ---------------------------------------------------------------- 5. moving a lecture
a, b = lecture("העברה", "א"), lecture("העברה", "ב")
write(os.path.join(b, "שלי.txt"), "של ב")
whole = files(a), files(b)
e = error(L.move_folder, a, b)
check("a lecture is never moved over another one: both stay whole", isinstance(e, FileExistsError) and (files(a), files(b)) == whole and read(os.path.join(b, "שלי.txt")) == "של ב", (e, files(a), files(b)))
os.makedirs(os.path.join(TMP, "empty"))
e = error(L.move_folder, a, os.path.join(TMP, "empty"))
check("...nor into the place of an empty folder", isinstance(e, FileExistsError) and files(a) == whole[0], e)
real_rename = os.rename
os.rename = lambda *x: (_ for _ in ()).throw(OSError(errno.EXDEV, "another drive"))
e = error(L.move_folder, a, b)
os.rename = real_rename
check("...also on another drive, where the lecture is copied", isinstance(e, FileExistsError) and (files(a), files(b)) == whole, (e, files(a), files(b)))
c = os.path.join(L.LIB_DIR, "העברה", "ג")
L.move_folder(a, c)
check("moved: whole in the new place, gone from the old one", files(c) == whole[0] and not os.path.exists(a), files(c))

# ---------------------------------------------------------------- 6. deleting a lecture: the Recycle Bin, or a copy that is kept
kept_dir = os.path.join(L.LOCAL_DIR, "deleted")
if os.name == "nt":
    import ctypes
    asked = []

    def windows(result=0, stopped=False, removes=True):
        def f(ref):
            import shutil
            op = ref._obj
            asked.append((op.wFunc, op.pFrom, op.fFlags))
            if removes:
                shutil.rmtree(op.pFrom)
            op.fAnyOperationsAborted = stopped
            return result
        return types.SimpleNamespace(shell32=types.SimpleNamespace(SHFileOperationW=f), kernel32=real_windll.kernel32)
    real_windll = ctypes.windll
    try:
        ctypes.windll = windows()
        d = lecture("מחיקה", "לסל")
        where = L.to_recycle_bin(d)
        func, name, flags = asked[0]
        check("a lecture is sent to the Recycle Bin", where == "bin" and func == 3 and name == d and not os.path.exists(kept_dir), (where, func, name))
        check("...so that it can be restored (FOF_ALLOWUNDO), with no question and no window of Windows", flags == 0x40 | 0x10 | 0x04 | 0x400, hex(flags))
        for say, how in (("Windows refused", {"result": 5, "removes": False}), ("it was stopped in the middle", {"stopped": True, "removes": False}),
                         ("Windows says it is done, and the folder is still there", {"removes": False})):
            ctypes.windll = windows(**how)
            d = lecture("מחיקה", "נשמרת")
            had = files(d)
            where = L.to_recycle_bin(d)
            kept = [os.path.join(kept_dir, n) for n in os.listdir(kept_dir)] if os.path.isdir(kept_dir) else []
            check(f"no Recycle Bin ({say}): a whole copy is kept in Hevanti's folder", where == "kept" and not os.path.exists(d) and kept and all(files(k) == had for k in kept), (where, kept))
    finally:
        ctypes.windll = real_windll
real_name, os.name = os.name, "posix"
try:
    d = lecture("מחיקה", "פעמיים")
    had = files(d)
    first, now = L.to_recycle_bin(d), L.time.strftime
    d = lecture("מחיקה", "פעמיים")
    second = L.to_recycle_bin(d)
    real_move, L.move_folder = L.move_folder, lambda *a: (_ for _ in ()).throw(PermissionError(13, "held"))
    d = lecture("מחיקה", "תפוסה")
    third = L.to_recycle_bin(d)
    L.move_folder = real_move
finally:
    os.name = real_name
kept = [n for n in os.listdir(kept_dir) if "פעמיים" in n]
check("two lectures of one name that are deleted: both copies are kept, whole", (first, second) == ("kept", "kept") and len(kept) == 2 and all(files(os.path.join(kept_dir, k)) == had for k in kept), (first, second, kept))
check("a lecture that cannot be moved is not called deleted, and stays whole", third == "" and files(d) and os.path.isfile(L.lecture_txt(d)), (third, files(d)))

# ---------------------------------------------------------------- 7. the downloaded recordings of a lecture
os.makedirs(L.VIDEO_DIR, exist_ok=True)
one, both = (write(os.path.join(L.VIDEO_DIR, n)) for n in ("one.mp4", "both.mp4"))
mine = write(os.path.join(TMP, "mine.mp4"))
d = lecture("הורדות", "א", {"path": mine, "video": one, "audio": both})
other = lecture("הורדות", "ב", {"path": both})
got = L.lecture_downloads(d)
check("the downloads of a lecture: only what Hevanti downloaded, never a file of the student's", sorted(got) == sorted(os.path.realpath(x) for x in (one, both)), got)
n = L.delete_downloads(got, [d])   # (the folder of the deleted lecture is still there, as when it is held)
check("deleting: a recording that another lecture uses stays, and the deleted lecture itself does not count", n == 1 and not os.path.exists(one) and os.path.exists(both) and os.path.exists(mine), (n, os.listdir(L.VIDEO_DIR)))
write(os.path.join(other, L.STATE_NAME), "{ damaged")
n = L.delete_downloads([os.path.realpath(both)], [d])
log = read(L.ERROR_LOG).split("\n--- ")[-1]
check("...and when nobody knows what another lecture uses, nothing is deleted", n == 0 and os.path.exists(both), n)
check("...with a line in the error log, that says the version and what happened", f"(גרסה {L.VERSION}) delete downloads" in log and "could not be read" in log, log[-300:])
check("nothing to delete", L.delete_downloads([], [d]) == 0)

# ---------------------------------------------------------------- 8. the terms that are suggested
check("the lists of terms that come with Hevanti are found", len(L.course_terms_db()) >= 50 and L.suggest_terms('סטטיקה של גוף קשיח')["terms"], len(L.course_terms_db()))
real_db = L.course_terms_db
L.course_terms_db = lambda: [
    {"name": "חומרים", "match": ["חומרים"], "terms": ["סגסוגת"]},
    {"name": "סטטיקה", "match": ["סטטיקה"], "terms": ["מומנט", " תגובת   סמך ", "Moment"]},
    {"name": "חוזק", "match": ["חוזק חומרים"], "terms": ["מאמץ", "moment"]},
    {"name": "מדר", "match": ['מד"ר'], "exclude": ["חלקיות"], "terms": ["לפלס"]},
    {"name": "קצר", "match": ["מד"], "terms": ["אסור"]},
    {"name": "דינמיקה", "match": ["דינמיקה"], "terms": ["תאוצה"]}]
S = L.suggest_terms
check("the list that fits the course's name", S("סטטיקה 1") == {"courses": ["סטטיקה"], "terms": ["מומנט", "תגובת סמך", "Moment"]}, S("סטטיקה 1"))
got = S("סטטיקה וחוזק חומרים")
check("two subjects in the name: two lists, no term twice, and not a list of a word that is already in another one", got == {"courses": ["חוזק", "סטטיקה"], "terms": ["מאמץ", "moment", "מומנט", "תגובת סמך"]}, got)
check("...and never three", len(S("סטטיקה, דינמיקה וחוזק חומרים")["courses"]) == 2, S("סטטיקה, דינמיקה וחוזק חומרים"))
check("quotes, spaces and signs in the name do not matter", all(S(x)["courses"] == ["מדר"] for x in ("מדר", 'מד"ר', "מד״ר 2", "מ.ד-ר", "מ ד ר")), [S(x)["courses"] for x in ("מדר", 'מד"ר', "מד״ר 2", "מ.ד-ר", "מ ד ר")])
check("a name that a list does not want, a name that fits nothing, no name", all(S(x) == {"courses": [], "terms": []} for x in ('מד"ר חלקיות', "היסטוריה", "", None)))
L.course_terms_db = real_db

# ---------------------------------------------------------------- 9. the glossary
C = "מילון"
check("no glossary yet", L.read_glossary(C) == [] and L.glossary_text(C) == "")
words = L.write_glossary(C, "מומנט;  תגובת   סמך\nNewton\nnewton\n# הערה\n\nf(x,y)\n" + "ת" * 90)
want = ["מומנט", "תגובת סמך", "Newton", "f(x,y)", "ת" * 60]
check("the glossary: a term in each line, none twice, a comma stays, a long one is cut", words == want and L.read_glossary(C) == want, L.read_glossary(C))
check("...the page gets the terms without the explanation at the top of the file", L.glossary_text(C) == "\n".join(want) and read(L.glossary_path(C)).startswith("# "), L.glossary_text(C)[:80])
real_replace = os.replace
os.replace = lambda *a: (_ for _ in ()).throw(PermissionError(13, "held"))
e = error(L.write_glossary, C, "אחר")
os.replace = real_replace
check("a glossary that another program holds stays as it was, and the caller is told", isinstance(e, PermissionError) and L.read_glossary(C) == want, (e, L.read_glossary(C)))
L.write_glossary(C, "\n".join(f"מונח {i}" for i in range(L.GLOSSARY_MAX + 7)))
got = L.read_glossary(C)
check("too many terms: the first ones are kept, and it is known how many were not", len(got) == L.GLOSSARY_MAX and got[0] == "מונח 0" and L.write_glossary.dropped == 7, (len(got), L.write_glossary.dropped))
L.write_glossary(C, "")
check("...and an empty glossary is empty again", L.read_glossary(C) == [] and L.write_glossary.dropped == 0)

# ---------------------------------------------------------------- 10. the syllabus
check("no syllabus", L.syllabus_info(C) == {"has": False, "chars": 0, "file": ""} and L.syllabus_info("אין קורס כזה") == {"has": False, "chars": 0, "file": ""}, L.syllabus_info(C))
write(L.syllabus_path(C), "שבוע 1\n")
write(os.path.join(L.course_dir(C), L.SYLLABUS_ORIG + ".pdf"))
write(os.path.join(L.course_dir(C), "שלי.txt"))
check("the syllabus, and the name of the file it came from", L.read_syllabus(C) == "שבוע 1" and L.syllabus_info(C) == {"has": True, "chars": 6, "file": L.SYLLABUS_ORIG + ".pdf"}, L.syllabus_info(C))
r = L.delete_syllabus(C)
check("deleted: both files, and nothing else of the course", r == {"ok": True} and files(L.course_dir(C)) == sorted([L.GLOSSARY_NAME, "שלי.txt"]), files(L.course_dir(C)))
check("...and a course with no folder is not an error", L.delete_syllabus("אין קורס כזה") == {"ok": True})

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
