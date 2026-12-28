"""Tests for "the AI of each course" inside the app (System/Program/live_transcribe.py), on a made-up library:
the course folder's AGENTS.md / GEMINI.md / CLAUDE.md, project links, the course's "now" file, the cloud copy,
the Gemini (Antigravity CLI) connection and the connector reading the course folder. Any OS:
  python3 tools/test_course_ai.py"""
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp()
os.environ["BZM_DATA_DIR"] = os.path.join(tmp, "data")
os.environ["BZM_GEMINI_DIR"] = os.path.join(tmp, "gemini")
os.environ["LOCALAPPDATA"] = os.path.join(tmp, "local")
os.environ["HOME"] = os.environ["USERPROFILE"] = os.path.join(tmp, "home")
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:500]))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):   # shown on the run's page (annotations)
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def unhide(p):
    """Windows cannot open a hidden file for writing (Hevanti hides the AI files)."""
    if os.name == "nt" and os.path.exists(p):
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(str(p), 0x80)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


C = "סטטיקה של גוף קשיח"
name = L.create_course(C, ["מומנט", "תגובת סמך"])
cd = L.course_dir(C)
check("new course", name == C and os.path.isdir(cd))
for n in L.AI_FILE_NAMES:
    p = os.path.join(cd, n)
    check(f"{n} written", os.path.isfile(p) and f'course="{C}"' in read(p) and read(p).startswith(L.AI_FILE_MARK))
    check(f"{n}: the live lecture rule", "LIVE LECTURE RULE" in read(p) and "START of every conversation" in read(p) and f'course="{C}"' in read(p))
    check(f"{n}: the two ready-made requests", all(x in read(p) for x in ("סכם הרצאה", "מצא את הרגע", "`moment`")))

# the student's own AGENTS.md is never replaced; Hevanti's own one is updated
unhide(os.path.join(cd, "AGENTS.md"))
with open(os.path.join(cd, "AGENTS.md"), "w", encoding="utf-8") as f:
    f.write("my own rules\n")
L.write_course_ai_files(C)
check("student's own AGENTS.md kept", read(os.path.join(cd, "AGENTS.md")) == "my own rules\n")
unhide(os.path.join(cd, "GEMINI.md"))
with open(os.path.join(cd, "GEMINI.md"), "w", encoding="utf-8") as f:
    f.write(L.AI_FILE_MARK + "\nold\n")
L.write_course_ai_files(C)
check("Hevanti's old GEMINI.md updated", f'course="{C}"' in read(os.path.join(cd, "GEMINI.md")))
check("course list ignores the AI files", L.course_names() == [C], L.course_names())

# project links: only that AI's own https site
for app, url, good in [("claude", "https://claude.ai/project/0199abc", True),
                       ("chatgpt", "https://chatgpt.com/g/g-p-68abc-statics/project", True),
                       ("gemini", "https://gemini.google.com/gem/abc123", True),
                       ("claude", "https://evil.example/claude.ai", False),
                       ("chatgpt", "javascript:alert(1)", False),
                       ("gemini", "http://gemini.google.com/gem/x", False)]:
    r = L.set_course_ai_link(C, app, url)
    check(f"link {app} {'accepted' if good else 'refused'}: {url[:40]}", bool(r.get("ok")) == good, r)
links = L.course_ai_links(C)
check("links saved per course", links["claude"].endswith("0199abc") and links["gemini"].endswith("abc123"), links)
check("link removed with an empty one", L.set_course_ai_link(C, "gemini", "")["links"]["gemini"] == "")
check("link for a missing course refused", not L.set_course_ai_link("אין כזה", "claude", "https://claude.ai/project/1").get("ok"))

info = L.course_ai_info(C)
check("instructions name the course", all(C in info["instructions"][a] for a in L.AI_APPS))
check("Claude's instructions use the tools with course", f'course="{C}"' in info["instructions"]["claude"])
check("cloud instructions name the Drive files", "עכשיו.txt" in info["instructions"]["chatgpt"])

# the course's "now" file follows now_watching.txt
lec = f"{C}/2026-10-15 10-00 הרצאה"
os.makedirs(os.path.join(L.LIB_DIR, *lec.split("/"), "שקופיות"), exist_ok=True)
with open(os.path.join(L.LIB_DIR, *lec.split("/"), "שקופיות", ".ocr.json"), "w", encoding="utf-8") as f:
    json.dump({"10-01-00.jpg": "Free body diagram\nΣM = 0"}, f)
body = (f"מצב: הרצאה חיה - התמלול רץ עכשיו (עברית) | קורס: {C}\nתמלול מלא: {lec}/2026-10-15 10-00 הרצאה.txt\n"
        f"צילום המסך האחרון: {lec}/שקופיות/10-01-00.jpg (מ-10:01:00)\n\nמה נאמר:\n[10:01:02] מומנט סביב A\n")
L.write_now_file(body)
cnow = os.path.join(cd, L.COURSE_NOW_NAME)
check("course now file written", os.path.isfile(cnow) and "מומנט סביב A" in read(cnow))
L.write_now_file("מצב: אין כרגע הרצאה חיה ולא צפייה בהקלטה.\n")
check("course now file says the lecture ended", "אין כרגע" in read(cnow), read(cnow)[:200])
L.write_now_file(body)

# cloud copy (a folder standing for Google Drive)
drive = os.path.join(tmp, "My Drive")
os.makedirs(drive)
check("no cloud copy before it is turned on", L.mirror_root() is None)
_other = os.path.join(tmp, "Some Folder")
os.makedirs(_other)
L.find_cloud_folders = lambda: [("Google Drive", drive)]   # (the test stands in for the folder Hevanti finds)
check("cloud: a folder that is not a cloud folder Hevanti found is refused", not L.set_mirror(_other).get("ok"))
r = L.set_mirror(drive)
check("cloud on", r.get("ok") and L.mirror_root() == os.path.join(drive, "הבנתי"), r)
with open(os.path.join(L.LIB_DIR, *lec.split("/"), "2026-10-15 10-00 הרצאה.txt"), "w", encoding="utf-8") as f:
    f.write("[10:01:02 | +0:01:02] מומנט סביב A\n")
L.MIRROR.now_changed(C)
L.MIRROR.lectures_changed(C)
now_cloud = os.path.join(drive, "הבנתי", C, "עכשיו.txt")
all_cloud = os.path.join(drive, "הבנתי", C, "כל ההרצאות.txt")
for _ in range(80):
    if os.path.isfile(now_cloud) and os.path.isfile(all_cloud) and "מומנט סביב A" in read(now_cloud) \
            and "מומנט סביב A" in read(all_cloud):    # both copies written, with the last line (an earlier copy may exist)
        break
    time.sleep(0.5)
check("cloud: now file", os.path.isfile(now_cloud) and "מומנט סביב A" in read(now_cloud))
check("cloud: slide text instead of a picture", os.path.isfile(now_cloud) and "Free body diagram" in read(now_cloud)
      and ".jpg" not in read(now_cloud), read(now_cloud) if os.path.isfile(now_cloud) else "")
check("cloud: all lectures", os.path.isfile(all_cloud) and "מומנט סביב A" in read(all_cloud))
check("cloud: instructions file", os.path.isfile(os.path.join(drive, "הבנתי", C, "קרא אותי - הוראות ל-AI.txt")))
# the cloud app holds both files while the last texts are written: they stay queued, and are written once it lets go (24.12.2026)
L.MIRROR.MIN_S = 2
cloud_dir = os.path.dirname(now_cloud)
held, real_replace = {"on": True, "tries": {}}, os.replace


def held_replace(src, dst, *a, **k):
    """Windows really refuses to replace the open file; elsewhere the refusal is made up."""
    if not held["on"] or str(dst) not in (now_cloud, all_cloud):
        return real_replace(src, dst, *a, **k)
    held["tries"].setdefault(str(dst), []).append(time.time())
    if os.name == "nt":
        return real_replace(src, dst, *a, **k)
    raise PermissionError(13, "held by the cloud app", dst)


def wait_for(ok, seconds):
    end = time.time() + seconds
    while time.time() < end and not ok():
        time.sleep(0.1)
    return ok()


def tmp_left():
    return [n for n in os.listdir(cloud_dir) if n.endswith(".tmp")]


handles = [open(p, encoding="utf-8") for p in (now_cloud, all_cloud)]
os.replace = held_replace
try:
    with open(os.path.join(L.LIB_DIR, *lec.split("/"), "2026-10-15 10-00 הרצאה.txt"), "a", encoding="utf-8") as f:
        f.write("[10:02:00 | +0:02:00] המשפט האחרון\n")
    L.MIRROR.scan()   # (the change is already seen: the scan of every minute does not write the file a second time by itself)
    L.write_now_file("מצב: אין כרגע הרצאה חיה ולא צפייה בהקלטה.\n")
    L.MIRROR.lectures_changed(C)
    tried = wait_for(lambda: all(len(held["tries"].get(p, [])) >= 2 for p in (now_cloud, all_cloud)), 25)
    check("cloud: a held file is tried again by itself (now, all lectures)", tried, held["tries"])
    check("cloud: tries on a held file are at least MIN_S apart",
          all(b - a >= L.MIRROR.MIN_S - 0.2 for t in held["tries"].values() for a, b in zip(t, t[1:])), held["tries"])
    check("cloud: no .tmp stays while the file is held", wait_for(lambda: not tmp_left(), 1), tmp_left())
finally:
    for h in handles:
        h.close()
    held["on"] = False
check("cloud: the last now text is written after the file is released", wait_for(lambda: "אין כרגע" in read(now_cloud), 15), read(now_cloud)[:200])
check("cloud: all lectures are written after the file is released", wait_for(lambda: "המשפט האחרון" in read(all_cloud), 15), read(all_cloud)[-200:])
check("cloud: no .tmp stays after the release", wait_for(lambda: not tmp_left(), 1), tmp_left())
os.replace = real_replace
check("cloud: a course that is gone is not a failure to try again",
      L.MIRROR.write_now(L.mirror_root(), "אין כזה") is True and L.MIRROR.write_course(L.mirror_root(), "אין כזה") is True)
# an existing cloud file that is not valid UTF-8 (cut by the cloud app, saved by another program) is replaced, and the thread lives on (24.12.2026)
bad = os.path.join(cloud_dir, "לא תקין.txt")
with open(bad, "wb") as f:
    f.write("שלום".encode("cp1255") + b"\xff\xfe")
try:
    put = L.Mirror._put(bad, "טקסט חדש\n")
except Exception as e:
    put = repr(e)
check("cloud: a file that is not valid UTF-8 is replaced", put is True and open(bad, "rb").read().decode("utf-8", "replace").strip() == "טקסט חדש", put)
if os.path.exists(bad):
    os.remove(bad)

# Hevanti closes (24.12.2026): the real main() in a process of its own, with the windows, the server and the shortcuts replaced. The lecture's
# text is in the cloud, the "no lecture now" text waits for MIN_S - and the process ends with os._exit, like the app.
CLOSER = r"""
import os, sys, threading, time
sys.path[:0] = [sys.argv[1], os.path.join(sys.argv[1], "..", "..", "tools")]
import _parts
import live_transcribe as L
_parts.whole(L)
mode, drive, course, live = sys.argv[2:6]
with open(live, encoding="utf-8") as f:
    live = f.read()
L.find_cloud_folders = lambda: [("Google Drive", drive)]
class Server:
    url, token = "http://127.0.0.1:1/", "t"
    class httpd:
        server_address = ("127.0.0.1", 1)
    def start(self): return True
    def stop(self): pass
L.AppServer = Server
L.another_window_open = lambda: False
L.close_our_windows = L.start_close_watch = L.set_window_icon = L.probe_gpu = L.model_check_async = lambda *a, **k: None
L.on_window_close = L.refresh_ai_apps = L.kick_catchup = L.key_nag_wanted = L.open_start_window = lambda *a, **k: None
L.kept_jobs = lambda: []
class NoKeys(threading.Thread):
    def run(self): pass
L.MiniHotkey = NoKeys
L._after_first_window = lambda quick: (L.MIRROR.start(), student())   # (a lecture starts only once Hevanti is up)
cloud = os.path.join(drive, "הבנתי", course, "עכשיו.txt")
def cloud_text():
    try:
        with open(cloud, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""
def student():   # a lecture runs, its text reaches the cloud, and Hevanti is closed (or killed, or left open for a while)
    if mode != "restart":
        L.write_now_file(live)
        end = time.time() + 30
        while "מומנט סביב A" not in cloud_text() and time.time() < end:
            time.sleep(0.05)
        print("LIVE_IN_CLOUD", "מומנט סביב A" in cloud_text(), flush=True)
        time.sleep(0.3)
    if mode == "crash":
        os._exit(0)
    if mode == "restart":
        end = time.time() + 15
        while "אין כרגע" not in cloud_text() and time.time() < end:
            time.sleep(0.1)
        os._exit(0)
    if mode == "slow":   # the cloud drive hangs
        real = os.replace
        def replace(a, b, *x, **k):
            if str(b).startswith(drive):
                print("HANGS", flush=True)
                time.sleep(60)
            return real(a, b, *x, **k)
        os.replace = replace
    print("QUIT", time.time(), flush=True)
    L.APP.quit_evt.set()
sys.argv = ["live_transcribe.py", "--app"]
r = L.main()
print("CLOSED", time.time(), flush=True)
L.hard_exit(0)
"""
closer = os.path.join(tmp, "closer.py")
with open(closer, "w", encoding="utf-8") as f:
    f.write(CLOSER)
live_txt = os.path.join(tmp, "live.txt")
with open(live_txt, "w", encoding="utf-8") as f:
    f.write(body)


def run_hevanti(mode):
    p = subprocess.run([sys.executable, closer, os.path.join(HERE, "System", "Program"), mode, drive, C, live_txt],
                       capture_output=True, timeout=120, env=dict(os.environ, PYTHONUTF8="1", BZM_NO_BROWSER="1"))
    return p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")


def quit_seconds(out):
    t = {x.split()[0]: float(x.split()[1]) for x in out.splitlines() if x.startswith(("QUIT ", "CLOSED "))}
    return t.get("CLOSED", 1e9) - t.get("QUIT", 0)


# (this process's own copy must not write into the same folder: its queue is empty and it writes nothing more until "cloud off")
wait_for(lambda: not L.MIRROR.due and not L.MIRROR.full_due and not L.MIRROR.full_retry, 15)
time.sleep(0.5)
out = run_hevanti("quit")
check("closing: the test really had the live text in the cloud", "LIVE_IN_CLOUD True" in out, out[-500:])
check("closing: the cloud says that no lecture runs", "אין כרגע" in read(now_cloud) and "מומנט סביב A" not in read(now_cloud), read(now_cloud)[:200] + out[-300:])
check("closing: no .tmp stays", not tmp_left(), tmp_left())
out = run_hevanti("slow")
check("closing: a cloud drive that hangs holds it for a few seconds at most", "HANGS" in out and quit_seconds(out) < 9, (quit_seconds(out), out[-500:]))
run_hevanti("crash")
check("crash: the cloud still says a lecture runs (what the next start has to fix)", "מומנט סביב A" in read(now_cloud))
run_hevanti("restart")
check("the start after a crash: the cloud, the course and the library say that no lecture runs",
      all("אין כרגע" in read(p) and "מומנט סביב A" not in read(p) for p in (now_cloud, cnow, L.NOW_FILE)),
      [read(p)[:120] for p in (now_cloud, cnow, L.NOW_FILE)])
stamp = read(now_cloud)
out = run_hevanti("restart")
check("a start with nothing out of date does not write the cloud file again", read(now_cloud) == stamp, read(now_cloud)[:200])

# closing while the thread is in the middle of a slow write: the last text waits for it, two writers never work at once
m2, log2 = L.Mirror(), []
inside = {"n": 0, "most": 0}


def slow_write(root, course):
    inside["n"] += 1
    inside["most"] = max(inside["most"], inside["n"])
    time.sleep(1)
    log2.append(course)
    inside["n"] -= 1
    return True


m2.write_now, m2.write_course = slow_write, lambda root, course: True
m2.start()
m2.now_changed(C)
wait_for(lambda: inside["n"] == 1, 10)
m2.now_changed(C)
done = m2.close(10) if hasattr(m2, "close") else None
check("closing during a write: the last text is written after it, never two writers at once",
      done is True and len(log2) == 2 and inside["most"] == 1, (done, log2, inside))
L.write_now_file(body)
check("cloud off", L.set_mirror("").get("ok") and L.mirror_root() is None)
check("cloud: a missing folder is refused", not L.set_mirror(os.path.join(tmp, "nope")).get("ok"))

# Gemini: Antigravity CLI's config (and Gemini CLI's, for school accounts); other servers kept
os.makedirs(os.path.dirname(L.antigravity_config_path()), exist_ok=True)
with open(L.antigravity_config_path(), "w", encoding="utf-8") as f:
    json.dump({"mcpServers": {"other": {"command": "x"}}}, f)
r = L.gemini_set(True)
ag = json.load(open(L.antigravity_config_path(), encoding="utf-8"))
check("Gemini: Antigravity config written", r.get("ok") and "hevanti" in ag["mcpServers"] and "other" in ag["mcpServers"], ag)
check("Gemini: connected", L.gemini_connected())
L.gemini_set(False)
ag = json.load(open(L.antigravity_config_path(), encoding="utf-8"))
check("Gemini: disconnected, other server kept", "hevanti" not in ag["mcpServers"] and "other" in ag["mcpServers"], ag)
check("Gemini: not connected", not L.gemini_connected())

# the connector, reading this library with the course
msgs = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "now", "arguments": {"course": "סטטיקה"}}}]
p = subprocess.run([sys.executable, L.MCP_SCRIPT, "--lib", L.LIB_DIR],
                   input=("\n".join(json.dumps(m, ensure_ascii=False) for m in msgs) + "\n").encode(),
                   capture_output=True, timeout=60)
res = {json.loads(x)["id"]: json.loads(x) for x in p.stdout.decode().splitlines()}
txt = " ".join(c.get("text", "") for c in res[1]["result"]["content"] if c.get("type") == "text")
check("connector: now in the course, no warning", "מומנט סביב A" in txt and "שימו לב" not in txt, txt[:300])

# Hevanti-Setup after the ZIP version: keep the lectures the ZIP version used (found from the AI connector it set)
old_lib = os.path.join(tmp, "Desktop", "Hevanti_v2.0", "ההרצאות שלי")
os.makedirs(os.path.join(old_lib, "סטטיקה"))
os.environ["APPDATA"] = os.path.join(tmp, "appdata")
os.makedirs(os.path.join(tmp, "appdata", "Claude"))
with open(os.path.join(tmp, "appdata", "Claude", "claude_desktop_config.json"), "w", encoding="utf-8") as f:
    json.dump({"mcpServers": {"hevanti": {"command": "py", "args": ["x.py", "--lib", old_lib]}}}, f)
saved_env, L.INSTALLED = os.environ.pop("BZM_DATA_DIR"), True
real_documents, L._documents = L._documents, lambda: os.path.join(tmp, "documents")   # (not this computer's real Documents)
os.environ["LOCALAPPDATA"] = os.path.join(tmp, "local2")
d = L._data_dir()
check("installed after the ZIP: keeps the ZIP's lectures", d == os.path.dirname(old_lib), d)
check("installed after the ZIP: remembered", L._data_dir() == d)
os.environ["LOCALAPPDATA"] = os.path.join(tmp, "local3")
os.rename(old_lib, old_lib + "x")
check("installed, nothing before: Documents\\הבנתי", L._data_dir().endswith("הבנתי"), L._data_dir())
os.environ["BZM_DATA_DIR"] = saved_env
L._documents = real_documents

# the folder's old name "ההרצאות שלי" is renamed to "הקורסים שלי" once, with everything in it
dd = os.path.join(tmp, "rename")
os.makedirs(os.path.join(dd, "ההרצאות שלי", "פיזיקה 2"))
r = L._lib_dir(dd)
check("old folder renamed to הקורסים שלי", r == os.path.join(dd, "הקורסים שלי") and os.path.isdir(os.path.join(r, "פיזיקה 2"))
      and not os.path.exists(os.path.join(dd, "ההרצאות שלי")), r)
check("already renamed: left as it is", L._lib_dir(dd) == r)
check("nothing yet: הקורסים שלי", L._lib_dir(os.path.join(tmp, "empty")).endswith("הקורסים שלי"))
# an AI app still set to the old name reads the renamed folder
p = subprocess.run([sys.executable, L.MCP_SCRIPT, "--lib", os.path.join(dd, "ההרצאות שלי")],
                   input=(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                      "params": {"name": "lectures", "arguments": {}}}) + "\n").encode(),
                   capture_output=True, timeout=60)
txt = json.loads(p.stdout.decode().splitlines()[0])["result"]["content"][0]["text"]
check("connector set to the old name still finds the courses", "פיזיקה 2" in txt, txt[:200])

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
