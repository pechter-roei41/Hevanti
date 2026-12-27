"""Answers through the student's own AI subscription (16.12.2026): Claude Code, Codex and Antigravity (agy), run as a CLI on this
computer, against a made-up CLI for each (no network, no real AI). It checks:
  - the command line holds only fixed words and Hevanti's own file: the instructions, the lecture and the question go through stdin
    or a file, and the CLI's tools, commands, MCP servers and saved sessions are turned off
  - each CLI's output is read as it comes and reaches the page through /api/ask, with the conversation so far
  - not installed, not logged in, the plan's limit, a CLI that does not start in time or stops in the middle: said in Hebrew, and the
    process is ended
  - a chosen CLI counts as "answers work" (no key needed: no "a key is a must" dialog), and the choice is saved
Any OS, about 20 seconds:
  python3 tools/test_cli.py"""
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp()
os.environ.update(BZM_DATA_DIR=os.path.join(tmp, "data"), LOCALAPPDATA=os.path.join(tmp, "local"), BZM_NO_BROWSER="1", BZM_NO_TOKEN="1",
                  PYTHONUTF8="1")
os.makedirs(os.environ["BZM_DATA_DIR"])
os.makedirs(os.environ["LOCALAPPDATA"])
FAKE = os.path.join(tmp, "fake_cli.py")
SEEN = os.path.join(tmp, "seen.json")
MODE = os.path.join(tmp, "mode.txt")
with open(FAKE, "w", encoding="utf-8") as f:
    f.write(r'''
import json, os, sys, time
app, args = sys.argv[1], sys.argv[2:]
if args[:1] in (["login"], ["auth"]):   # the sign-in: it waits in its own window for the browser (no stdin to read)
    json.dump({"app": app, "args": args, "stdin": "", "system": "", "cwd": os.getcwd()}, open(%r, "w", encoding="utf-8"))
    time.sleep(30); sys.exit(0)
data = sys.stdin.buffer.read().decode("utf-8")
sysfile = ""
for i, a in enumerate(args):
    if a == "--system-prompt-file": sysfile = args[i + 1]
    if a.startswith("model_instructions_file="): sysfile = json.loads(a.split("=", 1)[1])
system = open(sysfile, encoding="utf-8").read() if sysfile else ""
json.dump({"app": app, "args": args, "stdin": data, "system": system, "cwd": os.getcwd()}, open(%r, "w", encoding="utf-8"), ensure_ascii=False)
mode = open(%r, encoding="utf-8").read().strip()
def out(d):
    sys.stdout.write(json.dumps(d, ensure_ascii=False) + "\n"); sys.stdout.flush()
if mode == "login":
    if app == "claude": out({"type": "result", "subtype": "success", "is_error": True, "result": "Not logged in · Please run /login"})
    else: sys.stderr.write("Error: authentication required. Please sign in.\n")
    sys.exit(1)
if mode == "limit":
    if app == "codex": out({"type": "turn.failed", "error": {"message": "You've hit your usage limit. Try again later."}})
    else: sys.stderr.write("usage limit reached\n")
    sys.exit(1)
if mode == "nomodel" and "--model" in args:
    if app == "claude": out({"type": "result", "subtype": "success", "is_error": True, "result": "There's an issue with the selected model (gpt). It may not exist or you may not have access to it."})
    else: sys.stderr.write("Error: the requested model 'x' is not supported when using Codex with a ChatGPT account.\n")
    sys.exit(1)
if mode == "slow":
    time.sleep(30); sys.exit(0)
words = ["שלום ", "לכולם", "."]
if app == "claude":
    out({"type": "system", "subtype": "init", "tools": [], "mcp_servers": []})
    for i, w in enumerate(words):
        if mode == "cut" and i == 2: sys.exit(1)
        out({"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": w}}})
    out({"type": "result", "subtype": "success", "is_error": False, "result": "".join(words), "usage": {"input_tokens": 50, "output_tokens": 7}})
elif app == "codex":
    out({"type": "thread.started"}); out({"type": "turn.started"})
    out({"type": "item.completed", "item": {"id": "i1", "type": "agent_message", "text": "".join(words)}})
    out({"type": "turn.completed", "usage": {"input_tokens": 40, "output_tokens": 6}})
elif app == "agy":
    out({"event": "init", "init": {"cwd": os.getcwd()}})
    for w in words:
        out({"event": "step_update", "step_update": {"step_type": "agent_response", "state": "ACTIVE", "text_delta": w}})
    out({"event": "result", "result": {"status": "SUCCESS", "response": "".join(words)}})
''' % (SEEN, SEEN, MODE))
for a in ("claude", "codex", "agy"):
    os.environ["HEVANTI_CLI_" + a.upper()] = "|".join([sys.executable, FAKE, a])
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:400]))
    if not ok:
        fails.append(name)


def mode(m):
    with open(MODE, "w", encoding="utf-8") as f:
        f.write(m)


def seen():
    with open(SEEN, encoding="utf-8") as f:
        return json.load(f)


SECRET_Q = "מה זה מומנט התמד? & | ^ %PATH% \"quote\""
CTX = "[10:01:00] המרצה אמר שהנגזרת היא קצב שינוי\nהשאלה שלי: " + SECRET_Q
HIST = [{"q": "שאלה קודמת", "a": "תשובה קודמת"}]
body = L.tutor_body({"context": CTX, "question": SECRET_Q, "history": HIST, "where": "live"})

# ---- 1. each CLI answers, piece by piece, and only fixed words are on its command line ----
mode("ok")
for app in ("claude", "codex", "agy"):
    usage = {}
    pieces = list(L.cli_stream(app, body, usage))
    s = seen()
    if app == "agy":   # (its message is a JSON line: read the text in it)
        s["stdin"] = json.loads(s["stdin"].splitlines()[0])["message"]["content"]
    check(f"{app}: the answer arrives", "".join(pieces) == "שלום לכולם.", pieces)
    check(f"{app}: the question and the lecture go through stdin, never on the command line",
          SECRET_Q in s["stdin"] and "הנגזרת" in s["stdin"] and not any("מומנט" in a or "הנגזרת" in a for a in s["args"]), s["args"])
    check(f"{app}: the conversation so far goes with it", "שאלה קודמת" in s["stdin"] and "תשובה קודמת" in s["stdin"])
    instr = s["system"] or s["stdin"]
    check(f"{app}: Hevanti's instructions go with it (in a file of its own, or first in the message for agy)",
          "לעולם אל תמציא מה המרצה אמר" in instr and ("אתה פועל על " + L.CLI_APPS[app]["name"]) in instr and "Gemini של Google, דרך המפתח" not in instr, instr[:200])
    check(f"{app}: it runs in Hevanti's own empty folder (no project, no AGENTS.md)", os.path.normcase(s["cwd"]) == os.path.normcase(L.cli_dir()), s["cwd"])
    check(f"{app}: the instructions file is gone afterwards, and no process is left", os.listdir(L.cli_dir()) == [] and not L.CLI_PROCS, os.listdir(L.cli_dir()))
    if app == "claude":
        check("claude: no tools, no commands, no MCP, no saved session, safe mode",
              all(x in s["args"] for x in ("--safe-mode", "--disable-slash-commands", "--no-session-persistence", "--strict-mcp-config"))
              and s["args"][s["args"].index("--tools") + 1] == "", s["args"])
        check("claude: the tokens are counted", usage.get("promptTokenCount") == 50 and usage.get("candidatesTokenCount") == 7, usage)
    if app == "codex":
        check("codex: read-only, no approvals, no saved session, not the user's config, prompt from stdin",
              all(x in s["args"] for x in ("exec", "--json", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check", "read-only", 'approval_policy="never"'))
              and s["args"][-1] == "-", s["args"])
    if app == "agy":
        msg = json.loads(seen()["stdin"].splitlines()[0])
        check("agy: the message is one stream-json line (stdin), slash commands off", msg.get("event") == "user" and "--disable-slash-commands" in s["args"], s["args"])

# ---- 2. what goes wrong is said in Hebrew ----
for app in ("claude", "codex", "agy"):
    mode("login")
    try:
        list(L.cli_stream(app, body))
        check(f"{app}: not logged in is an error", False)
    except L.MathError as e:
        check(f"{app}: not logged in: says to press 'התחברות', with no terminal", e.kind == "login" and "התחברות" in str(e) and "טרמינל" not in str(e), str(e))
    mode("limit")
    try:
        list(L.cli_stream(app, body))
        check(f"{app}: the plan's limit is an error", False)
    except L.MathError as e:
        check(f"{app}: the plan's limit: said, as a quota (the page offers to copy to another AI)", e.kind == "quota" and "מגבלת השימוש" in str(e), str(e))
mode("slow")
t0 = time.time()
try:
    list(L.cli_stream("claude", body, start_timeout=2))
    check("slow: an error", False)
except L.MathError as e:
    check("a CLI that does not start to answer in time: said, within the limit, and the process is ended",
          "בזמן" in str(e) and time.time() - t0 < 8 and not L.CLI_PROCS, (str(e), time.time() - t0))
mode("cut")
got = []
try:
    for p in L.cli_stream("claude", body):
        got.append(p)
    check("cut: an error", False)
except L.MathError as e:
    check("a CLI that stops in the middle: what came is kept and the stop is said", got == ["שלום ", "לכולם"] and "באמצע" in str(e), (got, str(e)))
os.environ["HEVANTI_CLI_CODEX"] = ""
_which = L.cli_argv0
L.cli_argv0 = lambda app: None if app == "codex" else _which(app)
try:
    list(L.cli_stream("codex", body))
    check("missing: an error", False)
except L.MathError as e:
    check("not installed: says to press 'התקנה', with no terminal", e.kind == "missing" and "התקנה" in str(e) and "טרמינל" not in str(e), str(e))
L.cli_argv0 = _which
os.environ["HEVANTI_CLI_CODEX"] = "|".join([sys.executable, FAKE, "codex"])

# ---- 3. the parsing of each CLI's lines ----
st = {}
check("parse: claude's pieces", L.cli_parse("claude", json.dumps({"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "א"}}}), st) == ("א", False, None))
check("parse: claude's whole message is not given again after its pieces",
      L.cli_parse("claude", json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "א"}]}}), st) == ("", False, None))
st = {}
check("parse: codex gives only what is new in a growing message",
      L.cli_parse("codex", json.dumps({"type": "item.updated", "item": {"type": "agent_message", "text": "שלו"}}), st)[0] == "שלו"
      and L.cli_parse("codex", json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "שלום"}}), st)[0] == "ם")
check("parse: a line that is not JSON is skipped", L.cli_parse("agy", "Loading...", {}) == ("", False, None))
check("parse: agy's failed run is an error", L.cli_parse("agy", json.dumps({"event": "result", "result": {"status": "ERROR", "error": "boom"}}), {})[2] == "boom")

# ---- 4. through the server: the choice is saved, answers work with no key, the page gets the answer ----
mode("ok")
L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"
srv = L.AppServer()
check("server started", srv.start(), srv.url)


def cmd(d):
    req = urllib.request.Request(srv.url + "api/cmd", method="POST", headers={"Content-Type": "application/json", "X-BZM": "1"},
                                 data=json.dumps(d).encode("utf-8"))
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def ask(q):
    req = urllib.request.Request(srv.url + "api/ask", method="POST", headers={"Content-Type": "application/json", "X-BZM": "1"},
                                 data=json.dumps({"context": "[10:01:00] משהו\nהשאלה שלי: " + q, "question": q, "history": HIST}).encode("utf-8"))
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")


check("no key and no CLI chosen: answers do not work, and the key dialog is wanted", not L.math_has_key() and L.key_nag_wanted(True))
code, text = ask("שאלה")
check("...a question says to choose a key or a subscription", code == 400 and "מפתח או מנוי" in text, (code, text))
r = cmd({"action": "math_set", "via": "nothing"})
check("an unknown way is refused", r.get("ok") is False)
r = cmd({"action": "math_set", "via": "claude"})
check("choosing Claude is saved", r.get("ok") and L.math_settings().get("via") == "claude" and r["math"]["via"] == "claude" and r["math"]["cli_ok"] and r["math"]["ask"], r)
check("...with it the answers work and no 'a key is a must' dialog", L.math_has_key() and not L.key_nag_wanted(True))
L.save_settings(consent_ok=True)
check("...and the quick-start window is not held back for a missing key", "מפתח" not in L.quick_start_wanted()[1], L.quick_start_wanted())
code, text = ask("מה זה?")
check("a question through the server is answered by the CLI", code == 200 and text.startswith("שלום לכולם."), (code, text))
check("...the CLI got the conversation so far", "תשובה קודמת" in seen()["stdin"])
check("...and it is counted in the token log (no content)", any('"cli:claude:haiku"' in ln for ln in open(os.path.join(L.LOCAL_DIR, "tokens.jsonl"), encoding="utf-8")))
check("...Claude answers with the fast model unless another was chosen", seen()["args"][seen()["args"].index("--model") + 1] == "haiku", seen()["args"])
check("...and the page is told which models there are and which is chosen",
      [(m["id"], m["kind"]) for m in r["math"]["cli_apps"]["claude"]["models"]] == [("haiku", "מהיר"), ("sonnet", "מאוזן"), ("opus", "מתקדם")]
      and r["math"]["cli_apps"]["claude"]["model"] == "haiku" and len(r["math"]["cli_apps"]["codex"]["models"]) == 3
      and "agy" not in r["math"]["cli_apps"] and len(L.CLI_MODELS["agy"]) == 3, r["math"]["cli_apps"])
check("Gemini's subscription (Antigravity) is hidden in 2.33: not listed, not found, not chosen, no install or sign-in",
      "agy" not in r["math"]["cli"] and cmd({"action": "math_set", "via": "agy"}).get("ok") is False
      and cmd({"action": "cli_check", "app": "agy"}).get("ok") is False and cmd({"action": "cli_install", "app": "agy"}).get("ok") is False
      and cmd({"action": "cli_login", "app": "agy"}).get("ok") is False)
L.save_settings(math=dict(L.math_settings(), via="agy"))
check("...and a saved choice of it is not used (no answers, the page shows no choice)", L.cli_via() == "" and cmd({"action": "math_set"})["math"]["via"] == "")
L.save_settings(math=dict(L.math_settings(), via="claude"))
check("...and each CLI gets its model on the command line (Antigravity too)",
      all(L.cli_args(a, "f", L.CLI_MODELS[a][1][0])[-2:] == ["--model", L.CLI_MODELS[a][1][0]] or
          L.cli_args(a, "f", L.CLI_MODELS[a][1][0])[L.cli_args(a, "f", L.CLI_MODELS[a][1][0]).index("--model") + 1] == L.CLI_MODELS[a][1][0]
          for a in L.CLI_APPS))
check("Antigravity's words for a model the plan does not have are a model error",
      L.cli_error("agy", 'invalid model selection (--model "x"): model x is not recognized as a known model').kind == "model")
r = cmd({"action": "math_set", "cli_model": {"app": "claude", "model": "opus --dangerously"}})
check("a model that is not on the list is refused", r.get("ok") is False and L.cli_model("claude") == "haiku", r)
r = cmd({"action": "math_set", "cli_model": {"app": "agy", "model": "gemini-9"}})
check("...and so is a model for a CLI with no choice", r.get("ok") is False, r)
r = cmd({"action": "math_set", "cli_model": {"app": "claude", "model": "opus"}})
code, text = ask("מה זה?")
check("choosing Opus: the next question goes with --model opus", r.get("ok") and code == 200 and seen()["args"][seen()["args"].index("--model") + 1] == "opus"
      and r["math"]["cli_apps"]["claude"]["model"] == "opus", seen()["args"])
mode("nomodel")
code, text = ask("מה זה?")
check("a model the plan does not have: asked again with the CLI's own model, and answered", code == 200 and text.startswith("שלום") and "--model" not in seen()["args"], (code, text, seen()["args"]))
check("...and the token log says so (no model)", '"cli:claude"' in open(os.path.join(L.LOCAL_DIR, "tokens.jsonl"), encoding="utf-8").read().splitlines()[-1])
r = cmd({"action": "cli_check", "app": "claude"})
check("...'check the connection' says the chosen model is not in the plan", r.get("ok") and "לא זמין" in r.get("text", ""), r)
mode("ok")
L.save_settings(math=dict(L.math_settings(), cli_model={"claude": "gpt"}))
check("an unknown saved model falls back to the fast one", L.cli_model("claude") == "haiku")
cmd({"action": "math_set", "cli_model": {"app": "claude", "model": "haiku"}})
mode("login")
code, text = ask("מה זה?")
d = json.loads(text) if code != 200 else {}
check("not logged in through the server: the page gets the sentence, and it is not the quota", code == 400 and "התחברות" in d.get("error", "") and not d.get("quota"), (code, text))
r = cmd({"action": "cli_check", "app": "claude"})
check("...'check the connection' tells the page the next step is to sign in", r.get("ok") is False and r.get("need") == "login", r)
mode("ok")
r = cmd({"action": "cli_check", "app": "codex"})
check("'check the connection' answers", r.get("ok") and "Codex" in r.get("text", "") and r.get("found", {}).get("codex"), r)
r = cmd({"action": "math_set", "via": ""})
check("back to the Gemini key: the choice is removed", r.get("ok") and "via" not in L.math_settings() and not r["math"]["ask"], r)
# "התקנה": winget with the company's package (a made-up winget writes what it got, and "installs" by making the CLI found)
WG = os.path.join(tmp, "winget.py")
open(WG, "w", encoding="utf-8").write("import json,sys; json.dump(sys.argv[1:], open(%r, 'w'))\n" % os.path.join(tmp, "wg.json"))
os.environ["HEVANTI_WINGET"] = sys.executable + "|" + WG
saved = os.environ.pop("HEVANTI_CLI_AGY")
real_argv0 = L.cli_argv0
L.cli_argv0 = lambda app: None if app == "agy" else real_argv0(app)   # (not installed here, whatever this computer has)
L.cli_found("now")
L.CLI_HIDDEN.discard("agy")   # (the install itself is the same for every CLI: tried on Antigravity's package)
r = cmd({"action": "cli_install", "app": "agy"})
for _ in range(100):
    if (L.CLI_JOBS.get("agy") or {}).get("state") != "running":
        break
    time.sleep(0.1)
wg = json.load(open(os.path.join(tmp, "wg.json")))
check("'התקנה' runs winget with the company's own package, quietly, and nothing else",
      wg[:4] == ["install", "--id", "Google.AntigravityCLI", "--exact"] and "--silent" in wg and "--source" in wg, wg)
check("...when the program is still not found after it, the page is told it failed, with the site", L.CLI_JOBS["agy"]["state"] == "failed"
      and "antigravity.google" in L.CLI_JOBS["agy"]["text"], L.CLI_JOBS["agy"])
os.environ["HEVANTI_CLI_AGY"] = saved
L.cli_argv0 = real_argv0
L.CLI_JOBS.clear()
r = cmd({"action": "cli_install", "app": "agy"})
L.CLI_HIDDEN.add("agy")
check("...an installed program is not installed again", r.get("ok") and r["job"]["state"] == "done", r)
# "התחברות": the CLI's own sign-in; Hevanti waits for its status
SIGNED = os.path.join(tmp, "signed")
os.environ["HEVANTI_CLI_SIGNED"] = SIGNED
L.CLI_LOGIN_S = 20
mode("slow")   # (the sign-in window stays open while the student signs in)
r = cmd({"action": "cli_login", "app": "codex"})
time.sleep(1)
check("'התחברות' opens the sign-in and waits, saying what to do in the browser", r.get("ok") and L.CLI_JOBS["codex"]["state"] == "running"
      and "דפדפן" in L.CLI_JOBS["codex"]["text"], L.CLI_JOBS.get("codex"))
check("...with the CLI's own sign-in words", seen()["args"] == ["login"], seen()["args"])
open(SIGNED, "w").close()
for _ in range(60):
    if L.CLI_JOBS["codex"]["state"] != "running":
        break
    time.sleep(0.2)
r = cmd({"action": "cli_job", "app": "codex"})
check("...once the CLI says it is signed in, the page is told so", r["job"]["state"] == "done", r)
mode("ok")
# ---- finding the real installs, on any OS: Windows' layouts are passed in as folders and windows=True (they broke twice on 17.12.2026).
# tools/fixtures/cli/ holds real files from a Windows install: npm's codex.cmd, winget's codex-package.json, `claude auth status`
# (personal details replaced) and the --version lines (Hevanti does not read those; they are for the manual check in docs/testing.md).
FX = os.path.join(HERE, "tools", "fixtures", "cli")
saved_cx, saved_cl = os.environ.pop("HEVANTI_CLI_CODEX"), os.environ.pop("HEVANTI_CLI_CLAUDE", None)
# npm: the shim first names "%dp0%\node.exe" (the node next to it, if any) and only then the script
SHIM = os.path.join(tmp, "npmbin")
JS = os.path.join(SHIM, "node_modules", "@openai", "codex", "bin", "codex.js")
os.makedirs(os.path.dirname(JS))
open(JS, "w").close()
with open(os.path.join(FX, "npm-codex.cmd"), "rb") as f, open(os.path.join(SHIM, "codex.cmd"), "wb") as g:
    g.write(f.read())
a0 = L.cli_shim_argv(os.path.join(SHIM, "codex.cmd"), node="NODE")
check("npm's real codex.cmd: started as node with codex.js (not the node.exe it names first)", a0 == ["NODE", JS], a0)
open(os.path.join(SHIM, "node.exe"), "w").close()
a0 = L.cli_shim_argv(os.path.join(SHIM, "codex.cmd"))
check("...with the node.exe next to the shim when there is one", a0 == [os.path.join(SHIM, "node.exe"), JS], a0)
os.remove(JS)
check("...and nothing to start when npm's script is gone (the shim alone is not an install)",
      L.cli_shim_argv(os.path.join(SHIM, "codex.cmd"), node="NODE") is None)
open(JS, "w").close()
open(os.path.join(SHIM, "other.cmd"), "w").write('@ECHO off\r\n"%dp0%\\missing\\tool.exe" %*\r\n')
check("a shim that names an .exe that is not there: not installed", L.cli_shim_argv(os.path.join(SHIM, "other.cmd")) == [])
open(os.path.join(SHIM, "plain.cmd"), "w").write("@echo hi\r\n")
check("a .cmd that names no script: cannot tell (look for the .exe instead)", L.cli_shim_argv(os.path.join(SHIM, "plain.cmd")) is None)
check("a shim that cannot be read: not installed", L.cli_shim_argv(os.path.join(SHIM, "missing.cmd")) == [])
# winget's OpenAI.Codex: a long file name in its package folder (named by its real codex-package.json) and no "codex" command
PKS = os.path.join(os.environ["LOCALAPPDATA"], "Microsoft", "WinGet", "Packages")
PK = os.path.join(PKS, "OpenAI.Codex_Microsoft.Winget.Source_8wekyb3d8bbwe")
os.makedirs(PK, exist_ok=True)
with open(os.path.join(FX, "winget-codex-package.json"), "rb") as f, open(os.path.join(PK, "codex-package.json"), "wb") as g:
    g.write(f.read())
REAL = os.path.join(PK, json.load(open(os.path.join(FX, "winget-codex-package.json")))["entrypoint"])
check("winget's real codex-package.json names the long .exe", REAL.endswith("codex-x86_64-pc-windows-msvc.exe"), REAL)
check("...and before it is there, winget's codex is not found", L.cli_winget_exe("codex", windows=True) is None)
open(REAL, "w").close()
check("a program winget left in its package folder with no command is found by the name its package gives",
      L.cli_winget_exe("codex", windows=True) == REAL, L.cli_winget_exe("codex", windows=True))
EMPTY = os.path.join(tmp, "empty-path")
os.makedirs(EMPTY)
check("...also through cli_argv0, when no folder has a codex command", L.cli_argv0("codex", where=EMPTY, windows=True) == [REAL],
      L.cli_argv0("codex", where=EMPTY, windows=True))
check("...and not on another OS (winget is Windows')", L.cli_winget_exe("codex", windows=False) is None)
json.dump({"entrypoint": "..\\..\\evil.exe"}, open(os.path.join(PK, "codex-package.json"), "w"))
os.remove(REAL)
check("...and only a plain file name in that folder (not a path out of it)", L.cli_winget_exe("codex", windows=True) is None)
# winget's Antigravity: agy.exe right in its package folder, no package file (as on a real install)
PA = os.path.join(PKS, "Google.AntigravityCLI_Microsoft.Winget.Source_8wekyb3d8bbwe")
os.makedirs(PA)
open(os.path.join(PA, "agy.exe"), "w").close()
check("winget's agy.exe with no package file is found by its plain name", L.cli_winget_exe("agy", windows=True) == os.path.join(PA, "agy.exe"))
check("Claude Code has no winget folder here: not found", L.cli_argv0("claude", where=EMPTY, windows=True) is None)
check("the folders installers use are searched too (a fresh install is not in Hevanti's PATH yet)",
      all(os.path.join(*x).lower() in L.cli_search_path(windows=True).lower()
          for x in (("Microsoft", "WinGet", "Links"), (".local", "bin"), ("agy", "bin"), ("npm",))))
path0 = os.environ["PATH"]
os.environ["PATH"] = EMPTY
check("...and only on Windows (elsewhere just the PATH)", L.cli_search_path(windows=False) == EMPTY, L.cli_search_path(windows=False))
os.environ["PATH"] = path0
# Signed in or not, from each CLI's real status output (Claude Code: JSON with loggedIn; Codex: the exit code)
real_argv0 = L.cli_argv0


def status_says(text, code=0):
    prog = "import sys; sys.stdout.write(open(sys.argv[1], encoding='utf-8').read()); sys.exit(int(sys.argv[2]))"
    out = os.path.join(tmp, "status.txt")
    open(out, "w", encoding="utf-8").write(text)
    L.cli_argv0 = lambda app, *a, **k: [sys.executable, "-c", prog, out, str(code)]


status = open(os.path.join(FX, "claude-auth-status.json"), encoding="utf-8").read()
status_says(status)
check("Claude Code's real `auth status` (signed in) reads as signed in", L.cli_signed_in("claude") is True)
status_says(status.replace('"loggedIn": true', '"loggedIn": false'))
check("...and loggedIn false as not signed in", L.cli_signed_in("claude") is False)
status_says("Error: something else")
check("...and something that is not JSON as 'cannot tell'", L.cli_signed_in("claude") is None)
status_says("Logged in using ChatGPT")
check("Codex's real `login status` (exit 0) reads as signed in", L.cli_signed_in("codex") is True)
status_says("Not logged in", 1)
check("...and a non-zero exit as not signed in", L.cli_signed_in("codex") is False)
L.cli_argv0 = real_argv0
os.environ["HEVANTI_CLI_CODEX"] = saved_cx
if saved_cl is not None:
    os.environ["HEVANTI_CLI_CLAUDE"] = saved_cl
# Reading a slide through the subscription (17.12.2026): the picture goes with the message, the answer is the slide's text
mode("ok")
img = os.path.join(tmp, "09-00-00.jpg")
with open(img, "wb") as f:
    f.write(b"\xff\xd8\xff\xe0 a picture")
text, m = L.cli_read("claude", img)
sv = seen()
msg = json.loads(sv["stdin"]) if sv["stdin"].startswith("{") else {}
blocks = (msg.get("message") or {}).get("content") or []
check("Claude Code reads a slide: the picture in its JSON message on stdin, the reading instructions with it, the balanced model",
      text == "שלום לכולם." and m == "sonnet" and "--input-format" in sv["args"] and "stream-json" in sv["args"]
      and [b.get("type") for b in blocks] == ["image", "text"] and blocks[0]["source"]["media_type"] == "image/jpeg"
      and L.MATH_PROMPT in blocks[1]["text"] and img not in " ".join(sv["args"]), (m, sv["args"], text))
text, m = L.cli_read("codex", img)
sv = seen()
check("Codex reads a slide: the picture's file with --image, the instructions on stdin, the prompt from stdin",
      text == "שלום לכולם." and "--image=" + img in sv["args"] and sv["args"][-1] == "-" and L.MATH_PROMPT in sv["stdin"], sv["args"])
mode("nomodel")
text, m = L.cli_read("claude", img)
check("...a model the plan does not have: read again with the program's own", text == "שלום לכולם." and m == "", m)
mode("login")
try:
    L.cli_read("claude", img); ok = False
except L.MathError as e:
    ok = e.kind == "login"
check("...not signed in: a clear error, not an empty slide", ok)
mode("ok")
L.save_settings(math={"via": "claude", "on": True})
check("the formula switch works with only a subscription (no key)", L.math_on(L.math_settings()) and cmd({"action": "math_set"})["math"]["on"])
L.save_settings(math={})
r = cmd({"action": "math_set", "via": "claude"})
check("connecting a subscription turns the reading on, like a new key", r["ok"] and L.math_settings().get("on") is True, L.math_settings())
L.save_settings(math={"via": "claude", "on": False})
cmd({"action": "math_set", "via": "claude"})
check("...but a reading turned off stays off", L.math_settings().get("on") is False)
srv.stop()
print()
print("all passed" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
