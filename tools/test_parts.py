"""The program's files (System/Program/live_transcribe.py and its parts, hevanti_*.py beside it): that Hevanti's own Python finds a part, what the
student is told when one is missing, what a part may contain, that all of them are in the download, and that the tests' stand-ins reach
the parts. On copies in a temporary folder, with a made-up part. No packages needed, any OS:
  python3 tools/test_parts.py"""
import ast
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import zipfile

import _parts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), BZM_NO_BROWSER="1")
for d in ("data", "local"):
    os.makedirs(os.path.join(TMP, d))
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


# ------------------------------------------------------------------------------- 1. a part is found, or the student is told
# Hevanti's own Python has a ._pth file, so it does not look for modules beside the script. -I does the same in any Python.
HERE = os.path.join(TMP, "תיקייה עם רווח", "System", "Program")
os.makedirs(HERE)
MAIN = os.path.join(HERE, "live_transcribe.py")
code = read(os.path.join(_parts.PROGRAM, "live_transcribe.py"))
first = re.search(r"^(import|from) numpy|^try:\n    import numpy", code, re.M).start()
with open(MAIN, "w", encoding="utf-8") as f:   # (the parts are imported where the first import of a package is)
    f.write(code[:first] + "from hevanti_made_up import WORD\nprint('the part says', WORD)\n" + code[first:])
for n in _parts.names():
    shutil.copy(os.path.join(_parts.PROGRAM, n + ".py"), HERE)
LOG = os.path.join(TMP, "תיקייה עם רווח", "System", "error_log.txt")


def run(*args):
    r = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", MAIN, *args], capture_output=True, timeout=60, stdin=subprocess.DEVNULL, cwd=TMP)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


part = os.path.join(HERE, "hevanti_made_up.py")
with open(part, "w", encoding="utf-8") as f:
    f.write("WORD = 'hello'\n")
code_, out = run("--set-update-check", "off")
check("Hevanti's own Python finds a file of the program beside live_transcribe.py", code_ == 0 and "the part says hello" in out, (code_, out[-500:]))
os.remove(part)
code_, out = run("--app")
check("a file of the program is missing: Hevanti says which one and what to do", code_ != 0 and "hevanti_made_up.py" in out and "חסר קובץ של הבנתי" in out and "Hevanti-Setup" in out, (code_, out[-500:]))
check("...and it is in the error log", os.path.isfile(LOG) and "hevanti_made_up" in read(LOG), os.path.isfile(LOG))
with open(part, "w", encoding="utf-8") as f:
    f.write("import a_package_that_is_not_here\n")
code_, out = run("--app")
check("...a package that is missing is not called a file of Hevanti", code_ != 0 and "חסר קובץ של הבנתי" not in out and "a_package_that_is_not_here" in out, (code_, out[-500:]))

sys.path.insert(0, _parts.PROGRAM)
import live_transcribe as L  # noqa: E402

check("the message is only for a start of the program, not for a test that imports it", sys.excepthook is sys.__excepthook__, sys.excepthook)
if os.name == "nt":
    import ctypes
    shown, real = [], ctypes.windll
    ctypes.windll = types.SimpleNamespace(user32=types.SimpleNamespace(MessageBoxW=lambda *a: shown.append(a)))
    try:
        for args, browser in ((["--app"], ""), (["--uninstall"], ""), (["--set-update-check", "off"], ""), (["--disconnect-ai"], ""), (["--download-models"], ""), (["--app"], "1")):
            os.environ["BZM_NO_BROWSER"] = browser
            L._tell_missing("הודעה", ["live_transcribe.py"] + args)
    finally:
        ctypes.windll, os.environ["BZM_NO_BROWSER"] = real, "1"
    check("the message is a window when the student opens or removes Hevanti, never in the installer's quiet steps (it would wait for ever)", [a[1] for a in shown] == ["הודעה"] * 2, shown)

# ------------------------------------------------------------------------------- 2. what a part may contain
trees = {n: ast.parse(read(os.path.join(_parts.PROGRAM, n + ".py"))) for n in ["live_transcribe"] + _parts.names()}


def imported(tree):
    return {a.name.split(".")[0] for x in ast.walk(tree) if isinstance(x, ast.Import) for a in x.names} | {
        (x.module or "").split(".")[0] for x in ast.walk(tree) if isinstance(x, ast.ImportFrom)}


def rules(trees):
    """What is wrong with the files, in words."""
    wrong, where = [], {}
    for n, tree in trees.items():
        if n != "live_transcribe":
            if "live_transcribe" in imported(tree):
                wrong.append(f"{n} imports live_transcribe: a second copy of the program would be loaded (it runs as __main__)")
            for x in tree.body:
                if isinstance(x, (ast.Import, ast.ImportFrom)):
                    for m in imported(ast.Module([x], [])):
                        if m not in sys.stdlib_module_names and m not in trees:
                            wrong.append(f"{n} needs the package {m} to be imported at all: removing Hevanti has to work without packages (try:)")
            if any(isinstance(x, ast.Name) and x.id == "APP" or isinstance(x, ast.Constant) and x.value == "APP" for x in ast.walk(tree)):
                wrong.append(f"{n} uses APP, which is in live_transcribe only ('\"APP\" in globals()' would be False for ever, with no error): use current_app()")
        for x in tree.body:
            for name in [x.name] if isinstance(x, (ast.FunctionDef, ast.ClassDef)) else [t.id for t in getattr(x, "targets", []) if isinstance(t, ast.Name)]:
                if name in where:   # (twice in one file too: the later one wins for all the code, so moving one of them changes what the code does)
                    wrong.append(f"{name} is in {where[name]} and in {n}")
                where[name] = n
    changing = {n: {name for x in ast.walk(t) if isinstance(x, ast.Global) for name in x.names} for n, t in trees.items()}
    for n, tree in trees.items():
        for x in ast.walk(tree):
            for a in x.names if isinstance(x, ast.ImportFrom) else []:
                if a.name in changing.get(x.module, ()):
                    wrong.append(f"{n} copies {a.name} of {x.module}, which changes while the program runs: read it as {x.module}.{a.name}")
    return wrong


check("the parts keep the rules (docs/internals.md)", not rules(trees), rules(trees))
bad = rules({"live_transcribe": ast.parse("from hevanti_x import A, log\ndef log(): pass"), "hevanti_x": ast.parse("import os\nimport numpy\nA = 1\nA = 2\ndef log():\n    global A\n    import live_transcribe\n    if 'APP' in globals(): pass\n")})
check("...and a part that breaks them is found", len(bad) == 6, bad)

# ------------------------------------------------------------------------------- 3. every file is in what students download
out_zip = os.path.join(TMP, "Hevanti.zip")
r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build_zip.py"), out_zip], capture_output=True, timeout=120)
with zipfile.ZipFile(out_zip) as z:
    inside = {n.split("/", 1)[1] for n in z.namelist()}
program = {f"System/Program/{n}.py" for n in list(trees) + list(_parts.NOT_PARTS)}
check("every file of the program is in the ZIP", r.returncode == 0 and program <= inside, program - inside)
smoke, release, install = (read(os.path.join(ROOT, *p)) for p in ((".github", "workflows", "installer-smoke.yml"), (".github", "workflows", "release.yml"), ("tools", "smoke_install.ps1")))
check("a real installation is tried when a file of the program changes, on main and on a pull request", smoke.count('"System/Program/*.py"') == 2)
check("...and it looks for every one of them, and compiles them", "System\\Program\\*.py" in install and "py_compile $files" in install)
check("the release compiles every one of them", release.count("System/Program/*.py") == 2, release.count("System/Program/*.py"))
check("the test of the installed program does not help it to find its files", "sys.path" not in read(os.path.join(ROOT, "tools", "smoke_server.py")))

# ------------------------------------------------------------------------------- 4. the tests reach the parts
with open(os.path.join(HERE, "hevanti_made_up.py"), "w", encoding="utf-8") as f:
    f.write("LIMIT = 5\ndef inner():\n    return 'real'\ndef outer():\n    return inner(), LIMIT\ndef first(path):\n    with open(path) as f:\n        return f.read(3)\n")
with open(os.path.join(HERE, "small_main.py"), "w", encoding="utf-8") as f:
    f.write("from hevanti_made_up import LIMIT, inner, outer\nOWN = 1\n")
sys.path.insert(0, HERE)
import hevanti_made_up  # noqa: E402
import small_main as S  # noqa: E402

S.LIMIT = 1
check("(a stand-in that is put in the main file alone does not reach a part)", S.outer() == ("real", 5), S.outer())
_parts.whole(S)
S.LIMIT, S.inner, S.OWN = 1, lambda: "stand-in", 2
check("after whole(), a stand-in is used in the part too", S.outer() == ("stand-in", 1), S.outer())
check("...and a name that the part does not have is not added to it", S.OWN == 2 and not hasattr(hevanti_made_up, "OWN"))
# a file that another program holds: the tests put an open() of their own in the program, and take it away with del
def held(*a, **k):
    raise PermissionError("held")


S.open = held
try:
    got = hevanti_made_up.first(MAIN)
except PermissionError as e:
    got = str(e)
check("a stand-in for something of Python itself (open) reaches the part", got == "held", got)
del S.open
check("...and del gives back the real one, in both", hevanti_made_up.first(MAIN) and "open" not in vars(hevanti_made_up) and "open" not in vars(S), sorted(vars(hevanti_made_up)))
check("source() has the main file and the parts, and not hevanti_mcp.py", "the part says" in _parts.source(HERE) and "def outer" in _parts.source(HERE) and "hevanti_mcp" not in _parts.names())

SETS = re.compile(r"\bL\.\w+(?:, *[\w.\[\]\"']+)* *=(?!=)|, L\.\w+ *=(?!=)|setattr\(L,|swapped\(L,|patch\.object\(L,")
READS = re.compile(r"open\([^\n]*(?:\"live_transcribe\.py\"|L\.__file__)|(?:read|txt)\([^\n]*\"live_transcribe\.py\"")
no_whole, reads = [], []
for path in sorted(glob.glob(os.path.join(ROOT, "tools", "test_*.py"))):
    name, text = os.path.basename(path), read(path)
    if name == "test_parts.py":
        continue
    loads = text.count("import live_transcribe as L\n") + text.count("import live_transcribe as L  #")
    if SETS.search(text) and "pagekit.boot(" not in text and not 0 < loads <= text.count("_parts.whole(L)"):   # (pagekit.boot calls it)
        no_whole.append(name)
    reads += [f"{name}:{i}" for i, row in enumerate(text.splitlines(), 1) if READS.search(row)]
check("pagekit.boot calls it for the tests of the pages", "_parts.whole(L)" in read(os.path.join(ROOT, "tools", "pagekit.py")))
check("every test that puts a stand-in in the program calls _parts.whole(L) after the import", not no_whole, no_whole)
check("no test reads the text of live_transcribe.py alone (_parts.source() has the parts too)", [x.split(":")[0] for x in reads] == ["test_release_files.py"], reads)   # (the version number is there)

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.stdout.flush()
os._exit(1 if fails else 0)
