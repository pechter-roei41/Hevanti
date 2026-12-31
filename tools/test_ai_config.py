"""Writing Hevanti into the AI apps' settings (Claude for desktop, ChatGPT/Codex, Antigravity and Gemini CLI) and the cloud copy
(Mirror), in a temporary home folder (7.12.2026). Nothing of the real computer is read or written.

The rule for another app's settings file: add or remove only our entry, keep everything else, keep one backup of the original,
never touch a file that cannot be read, never leave a half-written file. The cloud copy: text only, never a picture, written again
only when it changed, and nothing when it is off.
"""
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "System", "Program"))
TMP = tempfile.mkdtemp()
for k, sub in (("BZM_DATA_DIR", "data"), ("LOCALAPPDATA", "local"), ("APPDATA", "roaming"), ("CODEX_HOME", "codex"), ("BZM_GEMINI_DIR", "gemini")):
    os.environ[k] = os.path.join(TMP, sub)
    os.makedirs(os.environ[k], exist_ok=True)
os.environ["BZM_NO_BROWSER"] = "1"
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:300]))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def read(p):
    with open(p, encoding="utf-8-sig") as f:
        return f.read()


def write(p, text, bom=False):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8-sig" if bom else "utf-8") as f:
        f.write(text)


def leftovers(folder):
    return [os.path.join(r, f) for r, _, fs in os.walk(folder) for f in fs if f.endswith((".tmp-hevanti", ".tmp"))]


# ---------------------------------------------------------------------------------------------------------------- Claude
cfg = os.path.join(os.environ["APPDATA"], "Claude", "claude_desktop_config.json")
check("Claude not installed: 'connect' says how to get it, and writes nothing",
      not L.claude_set(True).get("ok") and "claude.ai/download" in L.claude_set(True).get("error", "") and not os.path.exists(cfg))
os.makedirs(os.path.dirname(cfg))
store = os.path.join(os.environ["LOCALAPPDATA"], "Packages", "Claude_pzs8sxrjxfjjc", "LocalCache", "Roaming", "Claude", "claude_desktop_config.json")
os.makedirs(os.path.dirname(store))
orig = {"mcpServers": {"other": {"command": "x"}}, "globalShortcut": "Ctrl+Space", "עברית": "נשמרת"}
write(cfg, json.dumps(orig, ensure_ascii=False), bom=True)   # (a file saved with a BOM by another editor)
r = L.connect_app("claude", True)
d = json.loads(read(cfg))
check("Claude: connected, and the next step is said", r.get("ok") and "סגרו את Claude" in r.get("next", "") and r["status"]["claude"], r)
check("Claude: our entry runs the connector on this library", d["mcpServers"]["hevanti"] == L._mcp_entry()
      and d["mcpServers"]["hevanti"]["args"][-2:] == ["--lib", L.LIB_DIR] and d["mcpServers"]["hevanti"]["args"][0].endswith("hevanti_mcp.py"), d)
check("Claude: everything else in the file is kept (other servers, other settings, Hebrew)",
      d["mcpServers"]["other"] == {"command": "x"} and d["globalShortcut"] == "Ctrl+Space" and d["עברית"] == "נשמרת", d)
check("Claude: the Microsoft Store copy is written too, also before it has a config file of its own", os.path.isfile(store) and "hevanti" in json.loads(read(store))["mcpServers"])
check("Claude: one backup of the original, as it was", json.loads(read(cfg + ".before-hevanti")) == orig)
L.claude_set(False)
L.claude_set(True)
check("Claude: the backup is the original also after connecting again (not overwritten)", json.loads(read(cfg + ".before-hevanti")) == orig)
r = L.connect_app("claude", False)
d = json.loads(read(cfg))
check("Claude: disconnected, only our entry removed", r.get("ok") and "hevanti" not in d["mcpServers"] and d["mcpServers"]["other"] == {"command": "x"} and d["globalShortcut"] == "Ctrl+Space", d)
check("Claude: not connected any more", not L.claude_connected())
write(cfg, '{"mcpServers": {"other": ')   # broken by hand
before = read(cfg)
r = L.claude_set(True)
check("Claude: a file that cannot be read is not touched, and the student is told which file", not r.get("ok") and cfg in r.get("error", "") and read(cfg) == before, r)
write(cfg, json.dumps(["not", "an", "object"]))
check("Claude: a file that is JSON but not an object is not touched either", not L.claude_set(True).get("ok") and json.loads(read(cfg)) == ["not", "an", "object"])

# ---------------------------------------------------------------------------------------------------------------- ChatGPT (Codex)
toml_path = L.codex_config_path()
write(toml_path, 'model = "gpt-5"\n\n[mcp_servers.other]\ncommand = "x"\n\n[mcp_servers.hevanti]\ncommand = "old"\n\n[mcp_servers.hevanti.env]\nA = "1"\n\n[profiles.p]\nmodel = "o3"\n')
r = L.connect_app("chatgpt", True)
t = read(toml_path)
check("ChatGPT: connected", r.get("ok") and L.chatgpt_connected(), r)
check("ChatGPT: our old table and its sub-table are replaced, not doubled", t.count("[mcp_servers.hevanti]") == 1 and "command = \"old\"" not in t and "[mcp_servers.hevanti.env]" not in t, t)
check("ChatGPT: the other tables are kept", 'model = "gpt-5"' in t and "[mcp_servers.other]" in t and "[profiles.p]" in t and 'model = "o3"' in t, t)
try:
    import tomllib
    td = tomllib.loads(t)
    check("ChatGPT: the file is still valid TOML, and our entry reads back as it was written",
          td["mcp_servers"]["hevanti"]["command"] == L._mcp_entry()["command"] and td["mcp_servers"]["hevanti"]["args"] == L._mcp_entry()["args"]
          and td["mcp_servers"]["hevanti"]["env"] == L._mcp_entry()["env"] and td["profiles"]["p"]["model"] == "o3", td)
except ImportError:
    print("SKIP the TOML check (Python before 3.11)")
check("ChatGPT: a Windows path stays as it is (a literal string), a path with ' is quoted",
      L._toml_str("C:\\Users\\x") == "'C:\\Users\\x'" and L._toml_str("C:\\it's") == json.dumps("C:\\it's"))
L.connect_app("chatgpt", False)
t = read(toml_path)
check("ChatGPT: disconnected, only our table removed", "hevanti" not in t and "[mcp_servers.other]" in t and "[profiles.p]" in t, t)
before = read(toml_path)
check("ChatGPT: disconnecting when not connected changes nothing", L.chatgpt_set(False).get("ok") and read(toml_path) == before)

# ---------------------------------------------------------------------------------------------------------------- Gemini
check("Gemini: connecting writes Antigravity's file", L.gemini_set(True).get("ok") and "hevanti" in json.loads(read(L.antigravity_config_path()))["mcpServers"])
if os.path.exists(L.gemini_config_path()):
    os.remove(L.gemini_config_path())
L.gemini_set(False)
check("Gemini: disconnecting does not create Gemini CLI's file when it is not there", not os.path.exists(L.gemini_config_path()))
write(L.gemini_config_path(), json.dumps({"theme": "dark"}))
L.gemini_set(True)
g = json.loads(read(L.gemini_config_path()))
check("Gemini CLI (school accounts): written when it is there, with a longer timeout, its own settings kept",
      g["mcpServers"]["hevanti"].get("timeout") == 60000 and g["theme"] == "dark", g)
L.gemini_set(False)
check("Gemini: both files lose only our entry", not L.gemini_connected() and json.loads(read(L.gemini_config_path())).get("theme") == "dark")

check("connect_app: an app that is not known is refused", L.connect_app("copilot", True).get("ok") is False)

# ---------------------------------------------------------------------------------------------------------------- the settings file is held by its app
FILES = {"claude": cfg, "chatgpt": toml_path, "gemini": L.antigravity_config_path()}
for p in (cfg, store):
    write(p, json.dumps(orig, ensure_ascii=False))
logged, real_error, real_replace = [], L.save_error, os.replace


def held(a, b):
    raise PermissionError("held")


L.save_error, os.replace = lambda what: logged.append(what), held
try:
    for app, path in FILES.items():
        before = read(path)
        r = L.connect_app(app, True)
        check(f"{app}: its settings file is held: the student is told, and the file is as it was", not r["ok"] and "לא הצלחתי לכתוב" in r["error"] and "next" not in r and read(path) == before, r)
finally:
    L.save_error, os.replace = real_error, real_replace
check("...and each is in the error log (Gemini has two files)", logged == ["claude config", "codex config", "gemini config", "gemini config"], logged)

# ---------------------------------------------------------------------------------------------------------------- Hevanti's folder moved (at every start)
def all_text():
    return {p: read(p) for p in list(FILES.values()) + [store, L.gemini_config_path()]}


before = all_text()
L.refresh_connections()
check("a start with nothing connected: no app's settings are touched", all_text() == before)
for i, app in enumerate(L.AI_APPS):
    r = L.connect_app(app, True)
    check(f"{app}: connected again, and the settings page is told exactly which are connected", r["ok"] and [r["status"][a] for a in L.AI_APPS] == [k <= i for k in range(3)], r)
check("...and that Claude and Gemini are on this computer", r["status"]["claude_found"] and r["status"]["gemini_found"], r)
before, writes = all_text(), []
os.replace = lambda a, b: (writes.append(b), real_replace(a, b))[1]
try:
    L.refresh_connections()
finally:
    os.replace = real_replace
check("a start from the same place: nothing is written", not writes and all_text() == before, writes)
for name, value in (("LIB_DIR", os.path.join(TMP, "ספרייה אחרת")), ("MCP_SCRIPT", os.path.join(TMP, "new place", "hevanti_mcp.py"))):
    was = getattr(L, name)
    setattr(L, name, value)
    try:
        L.refresh_connections()
        now = all_text()
        check(f"{name} is somewhere else: the three connections point there", all((value in t or json.dumps(value, ensure_ascii=False)[1:-1] in t) and str(was) not in t
              and json.dumps(was, ensure_ascii=False)[1:-1] not in t for t in now.values()), [p for p, t in now.items() if value not in t])
        check("...and the rest of their settings is as it was", json.loads(now[cfg])["globalShortcut"] == "Ctrl+Space" and "[profiles.p]" in now[toml_path] and json.loads(now[L.gemini_config_path()])["theme"] == "dark")
    finally:
        setattr(L, name, was)
    L.refresh_connections()
check("...and back again", all_text() == before)

# ---------------------------------------------------------------------------------------------------------------- the installer's uninstaller, quietly
p = subprocess.run([sys.executable, L.__file__, "--disconnect-ai"], capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
state = L.connect_status()
check("Hevanti is removed: it is taken out of the three apps, and what is theirs stays", p.returncode == 0 and [state[a] for a in L.AI_APPS] == [False] * 3
      and json.loads(read(cfg))["mcpServers"] == orig["mcpServers"] and "[mcp_servers.other]" in read(toml_path), (p.returncode, state, p.stderr[-300:]))
check("no half-written file is left anywhere", not leftovers(TMP), leftovers(TMP))

# ---------------------------------------------------------------------------------------------------------------- the cloud copy
C = "פיזיקה 1"
L.create_course(C)
# One writer, as in the app: set_mirror() works on this copy, and its thread is not started (the test calls write_now itself). With the
# app's own thread running as well, both wrote the same עכשיו.txt.tmp at once and one of them lost its write (24.12.2026).
m = L.MIRROR = L.Mirror()
m.start = lambda: None
m.now_changed(C)
m.lectures_changed(C)
check("cloud off: nothing is queued", not m.due and not m.full_due)
drive = os.path.join(TMP, "My Drive")
os.makedirs(drive)
L.find_cloud_folders = lambda: [("Google Drive", drive)]
check("cloud on", L.set_mirror(drive).get("ok"))
root = L.mirror_root()
m.now_changed(C)
first_due = m.due[C]
m.now_changed(C)
check("a second change right away does not move the time it is written", m.due[C] == first_due)
m.last[C] = time.time()
del m.due[C]
m.now_changed(C)
check("after a copy, the next one waits at least MIN_S", m.due[C] >= m.last[C] + m.MIN_S - 0.01, (m.due[C] - m.last[C]))
sdir = os.path.join(L.LIB_DIR, C, "הרצאה 1", "שקופיות")
os.makedirs(sdir)
write(os.path.join(sdir, "a.jpg"), "picture")
write(os.path.join(sdir, ".ocr.json"), json.dumps({"a.jpg": "F = ma"}))
write(os.path.join(sdir, "b.jpg"), "picture")
write(os.path.join(L.course_dir(C), L.COURSE_NOW_NAME),
      f"השקופית שעל המסך עכשיו: {C}/הרצאה 1/שקופיות/a.jpg (לפני דקה)\nצילום המסך האחרון: {C}/הרצאה 1/שקופיות/b.jpg\nהמרצה: שלום\n")
m.write_now(root, C)
now_txt = os.path.join(root, L.clean_name(C), "עכשיו.txt")
body = read(now_txt)
check("cloud: the slide's text goes in place of its picture", "F = ma" in body and "a.jpg" not in body, body)
check("cloud: a slide with no text read says so, and has no file name", "(תמונה, בלי טקסט שנקרא)" in body and "b.jpg" not in body, body)
check("cloud: no picture is ever copied", not [f for r_, _, fs in os.walk(root) for f in fs if f.lower().endswith((".jpg", ".png"))])
mt = os.path.getmtime(now_txt)
time.sleep(0.05)
L.Mirror._put(now_txt, body)
check("cloud: the same text is not written again (the cloud app does not upload it again)", os.path.getmtime(now_txt) == mt)
m.write_course(root, "קורס שנמחק")
check("cloud: a course that is gone writes nothing", not os.path.exists(os.path.join(root, "קורס שנמחק")))
check("cloud: no key and no settings in the cloud folder", not [f for r_, _, fs in os.walk(drive) for f in fs if "settings" in f.lower()])
check("cloud off again", L.set_mirror("").get("ok") and L.mirror_root() is None)
check("no half-written file is left in the cloud folder", not leftovers(drive), leftovers(drive))

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.stdout.flush()
os._exit(1 if fails else 0)
