"""Run by the installed Python (tools/smoke_install.ps1): the installed program starts its server and serves its pages.
No model, no sound card, nothing downloaded: only what a student gets with Hevanti-Setup.exe.
  <install>\\python\\python.exe tools/smoke_server.py <install folder>"""
import importlib.util
import os
import sys
import tempfile
import urllib.request

root = sys.argv[1]
tmp = tempfile.mkdtemp(prefix="data ", dir=os.environ.get("SMOKE_DATA_UNDER") or None)   # (smoke_install.ps1 -Under: a Hebrew folder with spaces)
os.environ.update(BZM_DATA_DIR=os.path.join(tmp, "data"), LOCALAPPDATA=os.path.join(tmp, "local"), BZM_NO_BROWSER="1")
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)), flush=True)
    if not ok:
        fails.append(name)


# loaded by its path, and its folder is not added here: the program has to find its own files, as when the student opens it
spec = importlib.util.spec_from_file_location("live_transcribe", os.path.join(root, "System", "Program", "live_transcribe.py"))
L = sys.modules["live_transcribe"] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)

check("it imports from the installed folder", os.path.dirname(os.path.abspath(L.__file__)).lower().startswith(root.lower()), L.__file__)
app = L.APP if getattr(L, "APP", None) is not None else L.App()
L.APP = app
srv = L.AppServer()
check("the server starts", bool(srv.start()))
base = srv.url.rstrip("/")


def get(path):
    with urllib.request.urlopen(base + path, timeout=15) as r:
        return r.status, r.read()


VERSION_WORD = L.VERSION
for path, word in (("/", "הבנתי"), ("/player", "<"), ("/mini", "<"), ("/ask.js", "function"), ("/api/diag", VERSION_WORD)):
    try:
        code, body = get(path)
        text = body.decode("utf-8", "replace")
        check("serves " + path, code == 200 and len(body) > 100 and word in text, (code, len(body)))
    except Exception as e:  # noqa: BLE001
        check("serves " + path, False, e)

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.stdout.flush()
os._exit(1 if fails else 0)
