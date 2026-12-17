"""Removing Hevanti (System/uninstall.bat -> live_transcribe.py --uninstall), run for real on made-up folders (7.12.2026).

Every folder uninstall() may delete is moved into a temporary folder first, pip is never called (subprocess.run is replaced), and the
AI apps are fakes. What is checked: "no" deletes nothing; "yes" removes the models, the connection to the AI apps, the settings and the
key, and what was downloaded; the lectures go only after their own "yes"; the shared models folder keeps what is not Hevanti's; and
the .bat finds a Python and passes --uninstall.
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "System", "Program"))
TMP = tempfile.mkdtemp()
os.environ["BZM_DATA_DIR"] = os.path.join(TMP, "data")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "local")
os.environ["BZM_NO_BROWSER"] = "1"
os.makedirs(os.environ["BZM_DATA_DIR"])
os.makedirs(os.environ["LOCALAPPDATA"])
import live_transcribe as L  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:300]))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


pip_calls = []
subprocess.run = lambda args, *a, **k: pip_calls.append(list(args))   # (never the real pip)
shown = []
L.show = lambda text: shown.append(str(text))
ai = []
for app in ("claude", "chatgpt", "gemini"):
    setattr(L, app + "_connected", lambda: True)
    setattr(L, app + "_set", (lambda name: lambda on: (ai.append((name, on)), {"ok": True})[1])(app))


def put(path, text="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def setup():
    """A fresh made-up computer inside TMP; returns its folders."""
    base = tempfile.mkdtemp(dir=TMP)
    d = {k: os.path.join(base, k) for k in ("models", "public_models", "local", "old_local", "lib", "out", "screens")}
    L.MODEL_DIR, L.OLD_MODEL_DIR = d["models"], d["public_models"]
    L.LOCAL_DIR, L.OLD_LOCAL_DIR = d["local"], d["old_local"]
    L.LIB_DIR, L.OUT_DIR, L.SCREEN_DIR = d["lib"], d["out"], d["screens"]
    L.ERROR_LOG = os.path.join(base, "error_log.txt")
    for p in (L.MODEL_DIR, L.OLD_MODEL_DIR, L.LOCAL_DIR, L.OLD_LOCAL_DIR, L.LIB_DIR, L.OUT_DIR, L.SCREEN_DIR, L.ERROR_LOG):
        assert os.path.abspath(p).startswith(os.path.abspath(TMP)), p   # (a test never deletes outside its own folder)
    put(os.path.join(d["models"], "models--x", "model.bin"))
    ours = L._hevanti_model_subdirs()[0]
    put(os.path.join(d["public_models"], ours, "model.bin"))
    put(os.path.join(d["public_models"], "someone-elses-model", "weights.bin"))
    put(os.path.join(d["local"], "downloads", "rec.mp4"))
    with open(os.path.join(d["local"], "downloads", "rec.mp4"), "r+b") as f:
        f.truncate(12 * 1024 * 1024)   # (over 0.01GB: a smaller folder goes without a question)
    put(os.path.join(d["lib"], "קורס", "הרצאה", "הרצאה.txt"), "[10:00:00 | +0:00:00] שלום")
    put(L.ERROR_LOG)
    put(os.path.join(d["local"], "kept-audio", "1-2", "100.000.wav"), "x")   # (sound kept to transcribe after a lecture)
    setup.n = getattr(setup, "n", 0) + 1
    if os.path.isdir(os.path.dirname(L.SETTINGS_FILE)):   # (Linux CI: the settings folder may not exist yet - saving must make it)
        import shutil
        shutil.rmtree(os.path.dirname(L.SETTINGS_FILE))
    L.save_settings(consent_ok=True, check_updates=True, mini_opacity=50 + setup.n)   # (a new value each time: it is really written)
    return d, ours


def answers(*yes_no):
    it = iter(yes_no)
    asked = []
    L._ask = lambda q: (asked.append(q), next(it, False))[1]
    return asked


# 1. "no" to the first question: nothing is deleted, nothing is disconnected, pip is not called
d, ours = setup()
del pip_calls[:], ai[:], shown[:]
asked = answers(False)
L.uninstall()
check("'no' to 'remove Hevanti?': it says nothing was deleted", any("לא נמחק כלום" in x for x in shown), shown)
check("...the models, the downloads, the lectures and the settings are all still there",
      all(os.path.exists(p) for p in (os.path.join(d["models"], "models--x"), os.path.join(d["local"], "downloads"), d["lib"]))
      and any(os.path.exists(f) for f in L.settings_secret_files()))
check("...no AI app is disconnected and pip is not called", not ai and not pip_calls, (ai, pip_calls))

# 2. "yes" to everything
d, ours = setup()
settings_before = [f for f in L.settings_secret_files() if os.path.exists(f)]
del pip_calls[:], ai[:], shown[:]
asked = answers(True, True, True, True)   # remove; the shared packages; the downloads; the lectures
L.uninstall()
check("there were settings to delete (the test is real)", settings_before, settings_before)
check("'yes': Hevanti is taken out of Claude, ChatGPT and the Gemini CLI", sorted(ai) == [("chatgpt", False), ("claude", False), ("gemini", False)], ai)
check("...its own models folder goes whole", not os.path.exists(d["models"]))
check("...from the shared Public folder only Hevanti's model goes; another program's stays",
      not os.path.exists(os.path.join(d["public_models"], ours)) and os.path.exists(os.path.join(d["public_models"], "someone-elses-model", "weights.bin")))
check("...pip removes the tool's packages, and the shared ones after their own 'yes'",
      len(pip_calls) == 2 and pip_calls[0][-len(L.TOOL_PKGS):] == L.TOOL_PKGS and pip_calls[1][-len(L.SHARED_PKGS):] == L.SHARED_PKGS
      and all(c[1:4] == ["-m", "pip", "uninstall"] for c in pip_calls), pip_calls)
check("...the settings and the key, and every copy of them, are gone", not any(os.path.exists(f) for f in L.settings_secret_files()))
check("...the downloaded recordings go", not os.path.exists(d["local"]))
check("...the lectures go (after their own question, which names the folder)", not os.path.exists(d["lib"]) and any(d["lib"] in q for q in asked), asked)
check("...the error log goes", not os.path.exists(L.ERROR_LOG))
check("...and it ends by saying what is left to do by hand", shown and any("ידנית" in x for x in shown[-3:]), shown[-3:])

# 3. "yes" to remove, "no" to the rest: the key still goes, the lectures and the shared packages stay
d, ours = setup()
del pip_calls[:], ai[:], shown[:]
asked = answers(True, False, False, False)
L.uninstall()
check("'no' to the shared packages: only the tool's are removed", len(pip_calls) == 1 and pip_calls[0][-len(L.TOOL_PKGS):] == L.TOOL_PKGS, pip_calls)
check("'no' to the downloads and the lectures: the key and the settings go all the same", not any(os.path.exists(f) for f in L.settings_secret_files()))
check("...the lectures stay, and it says so", os.path.exists(os.path.join(d["lib"], "קורס", "הרצאה", "הרצאה.txt")) and any("נשארו" in x for x in shown), shown)
check("...the downloads stay", os.path.exists(os.path.join(d["local"], "downloads", "rec.mp4")))
check("...but sound kept from a lecture to transcribe later goes all the same (it is lecture audio)", not os.path.exists(os.path.join(d["local"], "kept-audio")))
check("the key is deleted BEFORE the questions about the recordings and the lectures",
      [i for i, x in enumerate(shown) if "המפתח נמחקו" in x][0] < min(i for i, x in enumerate(shown) if "נשארו" in x), shown)

# 4. the .bat: it finds a Python (Hevanti's own first), passes --uninstall, and says what to do by hand when there is none
bat = open(os.path.join(ROOT, "System", "uninstall.bat"), encoding="utf-8").read()
check("uninstall.bat runs live_transcribe.py --uninstall", '"%SCRIPT%" --uninstall' in bat and 'SCRIPT=Program\\live_transcribe.py' in bat)
check("...with Hevanti's own Python first (the ZIP's, then the installer's), then py / python",
      bat.index("%~dp0python\\python.exe") < bat.index("%~dp0..\\python\\python.exe") < bat.index("py -%%V") < bat.index("python -c"))
check("...in UTF-8 (the questions are in Hebrew)", "chcp 65001" in bat and "PYTHONIOENCODING=utf-8" in bat)
check("...and with no Python it names the folders to delete by hand, and stops", "Python not found" in bat and "Hevanti\\models" in bat and "exit /b 1" in bat)
src = open(os.path.join(ROOT, "System", "Program", "live_transcribe.py"), encoding="utf-8").read()
check("--uninstall in the command line runs uninstall()", '"--uninstall" in sys.argv' in src and "uninstall()" in src[src.index('"--uninstall" in sys.argv'):][:200])
iss = open(os.path.join(ROOT, "installer", "hevanti.iss"), encoding="utf-8").read()
check("the installer's own uninstall takes Hevanti out of the AI apps too (--disconnect-ai)", "--disconnect-ai" in iss)
_prep = iss[iss.find("function PrepareToInstall"):]
check("the installer stops Hevanti's own Python before copying (else locked files make it ask for a reboot)",
      "function PrepareToInstall" in iss and "ExpandConstant('{app}\\python\\')" in _prep and "Stop-Process" in _prep and "ewWaitUntilTerminated" in _prep)

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.stdout.flush()
os._exit(1 if fails else 0)
