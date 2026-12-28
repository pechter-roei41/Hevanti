"""Regression tests for the two P1 findings of the review of 22.11.2026:
1. site/index.html: the "⋯" menu of the demo (hidden + inline display:flex) was always visible.
2. The helper that force-stops the profile browsers listed them AFTER its pause, so it could kill a window this run opened meanwhile
   (the prewarmed floating window).
  python3 tools/test_review_1122.py"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ.update(BZM_DATA_DIR=os.path.join(TMP, "data"), LOCALAPPDATA=os.path.join(TMP, "local"), BZM_NO_BROWSER="1", PYTHONUTF8="1")
os.makedirs(os.environ["LOCALAPPDATA"], exist_ok=True)
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:400]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


# ---- 1. the landing page: an element with `hidden` stays hidden even with an inline display
site = open(os.path.join(HERE, "site", "index.html"), encoding="utf-8").read()
check("site: a global [hidden]{display:none!important} rule exists", "[hidden]{display:none!important}" in site)

try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        exe = os.environ.get("HEVANTI_TEST_CHROMIUM")
        try:
            br = pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch(channel="msedge")
        except Exception:
            br = pw.chromium.launch()
        for w in (1280, 320):
            pg = br.new_page(viewport={"width": w, "height": 900})
            pg.goto("file:///" + os.path.join(HERE, "site", "index.html").replace("\\", "/"))
            d0 = pg.evaluate("getComputedStyle(document.getElementById('winMenu')).display")
            pg.click("#menuBtn")
            d1 = pg.evaluate("getComputedStyle(document.getElementById('winMenu')).display")
            pg.keyboard.press("Escape")
            d2 = pg.evaluate("getComputedStyle(document.getElementById('winMenu')).display")
            check(f"site {w}px: menu hidden on load, open after the button, hidden again after Esc", (d0, d1, d2) == ("none", "flex", "none"), (d0, d1, d2))
            pg.close()
        # the landing page of 24.12.2026: the download is seen without scrolling, the stars of the demo are also on its time axis,
        # and a phone (which cannot run the Windows file) gets a button that sends the link to the computer
        url = "file:///" + os.path.join(HERE, "site", "index.html").replace("\\", "/")
        pg = br.new_page(viewport={"width": 1280, "height": 640})
        pg.goto(url)
        bottom = pg.evaluate("document.querySelector('.hero a.desk').getBoundingClientRect().bottom")
        check("site: the download button is on the first screen of a laptop, and the phone's button is not shown", bottom < 640 and not pg.is_visible(".hero .send"), bottom)
        shown = "[...document.querySelectorAll('#axMount .axs:not(.off)')].map(e => e.dataset.ax).join()"
        s0 = pg.evaluate(shown)
        pg.click("#linesMount button[data-id=l2]")
        s1 = pg.evaluate(shown)
        pg.click("#linesMount button[data-id=l5]")
        s2 = pg.evaluate(shown)
        check("site: a line marked with a star is marked on the time axis too, and is taken off with it", (s0, s1, s2) == ("l5", "l2,l5", "l2"), (s0, s1, s2))
        pg.close()
        cx = br.new_context(viewport={"width": 320, "height": 640}, is_mobile=True, has_touch=True)
        pg = cx.new_page()
        pg.goto(url)
        pg.wait_for_timeout(300)
        top = pg.is_visible(".hero .send") and not pg.is_visible(".hero a.desk") and not pg.is_visible(".sticky")
        pg.evaluate("document.querySelector('#window').scrollIntoView()")
        pg.wait_for_timeout(900)
        check("site on a phone: the main button sends the link, the bar at the bottom shows once it is out of sight, nothing scrolls sideways",
              top and pg.is_visible(".sticky .send") and pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), top)
        check("site on a phone: the button of the bar has the page's own font", "Assistant" in pg.evaluate("getComputedStyle(document.querySelector('.sticky .send')).fontFamily"))
        pg.evaluate("Object.defineProperty(navigator, 'share', {value: undefined}); Object.defineProperty(navigator, 'clipboard', {value: {writeText: () => Promise.reject(new Error('no'))}})")
        pg.click(".sticky .send")
        pg.wait_for_timeout(100)
        check("site on a phone: when the link cannot be copied the button shows the address, it never says it was copied", "hevanti-app.netlify.app" in pg.inner_text(".sticky .send"))
        cx.close()
        br.close()
except ImportError:
    print("SKIP site menu in a browser: playwright is not installed")
except Exception as e:  # no browser to launch
    if os.environ.get("GITHUB_ACTIONS"):
        check("site menu in a browser", False, e)
    else:
        print("SKIP site menu in a browser:", str(e)[:200])

# ---- 2. the profile-kill helper lists first, sleeps, then stops only what it listed
ks = L._profile_kill_script([os.path.join(TMP, "profile")])
i_list, i_sleep, i_stop = ks.index("Get-CimInstance"), ks.index("Start-Sleep"), ks.index("Stop-Process")
check("kill helper: processes are listed before the pause, stopped after it", i_list < i_sleep < i_stop, ks)
check("kill helper: stops only listed ids and checks the creation time (no pid reuse)", "$old" in ks and "CreationDate" in ks and "ProcessId=$id" in ks)

if os.name == "nt":
    # a stand-in "chrome.exe" (a copy of python) whose command line holds the profile folder
    exe = os.path.join(TMP, "chrome.exe")
    prof = os.path.join(TMP, "profile")
    os.makedirs(prof, exist_ok=True)
    try:
        shutil.copy2(sys.executable, exe)
        for dll in os.listdir(os.path.dirname(sys.executable)):
            if dll.lower().startswith(("python3", "vcruntime")) and dll.lower().endswith(".dll"):
                shutil.copy2(os.path.join(os.path.dirname(sys.executable), dll), TMP)
    except OSError:
        exe = None
    procs = []
    if exe:
        def decoy():
            return subprocess.Popen([exe, "-c", "import time; time.sleep(60)", "--user-data-dir=" + prof],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        try:
            old = decoy()
            procs.append(old)
            time.sleep(1.0)
            if old.poll() is not None:
                print("SKIP kill helper run: the stand-in process does not start")
            else:
                # the helper writes a marker file once it has listed the processes (right before its pause), so the test does not guess
                # how long PowerShell takes to start (slow on a CI runner); the pause is made longer so the new window is surely inside it
                marker = os.path.join(TMP, "listed.flag")
                script = L._profile_kill_script([prof])
                assert "Start-Sleep -Seconds 2" in script
                script = script.replace("Start-Sleep -Seconds 2", "Set-Content -Path '" + marker + "' -Value 1; Start-Sleep -Seconds 8")
                helper = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
                t0 = time.time()
                while not os.path.exists(marker) and time.time() - t0 < 90 and helper.poll() is None:
                    time.sleep(0.2)
                new = decoy()       # opened while the helper pauses (the prewarmed floating window)
                procs.append(new)
                helper.wait(90)
                time.sleep(0.5)
                check("kill helper (run): the old window is stopped", old.poll() is not None)
                check("kill helper (run): a window opened during the pause survives", new.poll() is None)
        finally:
            for p in procs:
                try:
                    p.kill()
                except Exception:
                    pass
    else:
        print("SKIP kill helper run: could not copy the interpreter")


# ---- 3. P2 of the same review
app_html = open(os.path.join(HERE, "System", "Program", "app.html"), encoding="utf-8").read()
# (the live card of the home page, with its long course name, was removed on 30.11.2026: home is the same during a lecture)
readme_txt = open(os.path.join(HERE, "README.txt"), encoding="utf-8").read()
check("README.txt: the 'running late' threshold names both the graphics card and the CPU case", "בלי כרטיס מסך" in readme_txt and "מאחר ביותר מ-10 שניות" not in readme_txt)
check("first-run privacy summary names the text of earlier slides", "והטקסט של השקפים, ול‑Gemini גם תמונת השקף), ושקפים של נוסחאות" in app_html)
check("display settings: the sentence says which settings reach the small windows (zoom does not)",
      'חל רק על האפליקציה' in app_html and "וחל גם על החלון הצף ועל חלון ההתחלה המהירה" not in app_html)

# a rename whose folder move fails puts the transcript back under its old name (the rollback itself, review 22.11.2026)
import live_transcribe as L2  # noqa: E402
L.create_course("קורס החזרה")
lec = os.path.join(L.course_dir("קורס החזרה"), "הרצאה")
os.makedirs(lec, exist_ok=True)
with open(L.lecture_txt(lec), "w", encoding="utf-8") as f:
    f.write("[09:01:00 | +0:01:00] שלום" + chr(10))
app = L.APP if getattr(L, "APP", None) is not None else L.App()
L.APP = app
real_move = os.rename


def failing_move(*a, **k):
    raise OSError("locked")


os.rename = failing_move   # (what move_folder calls; shutil.move until 26.12.2026)
try:
    r = app.change_lecture("rename_lecture", {"f": "קורס החזרה/הרצאה", "name": "שם חדש"})
finally:
    os.rename = real_move
check("rename: a failed folder move reports the failure", r.get("ok") is False, r)
check("rename: after a failed folder move the transcript is back under its old name", os.path.isfile(os.path.join(lec, "הרצאה.txt")) and not os.path.isfile(os.path.join(lec, "שם חדש.txt")), os.listdir(lec))
check("rename: the lecture is still in the library", len(L.lecture_dirs()) == 1, L.lecture_dirs())

# ---- 4. P3 of the same review
mini_html = open(os.path.join(HERE, "System", "Program", "mini.html"), encoding="utf-8").read()
check("mini: 'use strict' comes before the first function (it is a directive again)", mini_html.index('"use strict";') < mini_html.index("function heN("))
check("mini: a double click on 'to the app' sends the command once", "if (appOpening) return; appOpening = true;" in mini_html)
check("app: home is drawn again when the library arrives", "if (view === \"home\") drawHome();" in app_html[app_html.index("async function loadLib"):app_html.index("function courseList")])   # (the "lecture saved" home it once redrew was removed on 30.11.2026)
check("app: a missing lecture drops the pending question box / tab", 'pendingTab = ""; pendingQa = -1; $("#pastAxis").hidden = true; if (pendingAsk === f) pendingAsk = ""; return; }' in app_html)
ask_js = open(os.path.join(HERE, "System", "Program", "ask.js"), encoding="utf-8").read()
check("ask.js: the basis line keeps the time left-to-right and the words in their own direction", 'tm.dir = "ltr"; tx.dir = "auto"' in ask_js)
check("app: the guide says 'the floating window', not 'the questions window'", "חלון השאלות" not in app_html)

# the developer run log: capped, and without the user's folder, name and e-mail
os.environ["USERNAME"] = "dana"
home = os.path.expanduser("~")
t = L.scrub_user("path " + home + "\\x by dana mail dana@example.com")
check("run log scrub: the home folder, the user name and e-mail addresses go", home not in t and "dana" not in t and "<user>" not in t.replace("<user>", "") , t)
rl_dir = os.path.join(TMP, "rl")
os.makedirs(os.path.join(rl_dir, "Hevanti"), exist_ok=True)
old_env = (L.RUN_LOG_ON, dict(L._RUN_LOG), L.RUN_LOG_MAX, os.environ.get("LOCALAPPDATA"))
os.environ["LOCALAPPDATA"] = rl_dir
L.RUN_LOG_ON, L._RUN_LOG["path"], L._RUN_LOG["failed"], L.RUN_LOG_MAX = True, None, False, 300
for i in range(30):
    L._run_log("line %d from dana at dana@example.com" % i)
size = os.path.getsize(os.path.join(rl_dir, "Hevanti", "run_log.txt"))
body = open(os.path.join(rl_dir, "Hevanti", "run_log.txt"), encoding="utf-8").read()
check("run log: capped (the file rolled over to run_log.old.txt)", size < 600 and os.path.exists(os.path.join(rl_dir, "Hevanti", "run_log.old.txt")), size)
check("run log: no user name or e-mail in it", "dana@" not in body and "from dana" not in body, body[:200])
L.RUN_LOG_ON, L.RUN_LOG_MAX = old_env[0], old_env[2]
L._RUN_LOG.update(old_env[1])
os.environ["LOCALAPPDATA"] = old_env[3]

# uninstall: in the shared Public folder only Hevanti's own "fast" model folders go
md = os.path.join(TMP, "shared")
os.makedirs(os.path.join(md, "fast", "ours__model"))
open(os.path.join(md, "fast", "ours__model", ".complete"), "w").close()
os.makedirs(os.path.join(md, "fast", "someone-elses"))
open(os.path.join(md, "fast", "someone-elses", "weights.bin"), "w").close()
L._remove_hevanti_models(md)
check("uninstall: another program's folder inside 'fast' stays", os.path.exists(os.path.join(md, "fast", "someone-elses", "weights.bin")))
check("uninstall: Hevanti's own model folder inside 'fast' goes", not os.path.exists(os.path.join(md, "fast", "ours__model")))
md2 = os.path.join(TMP, "shared2")
os.makedirs(os.path.join(md2, "fast", "ours__model"))
open(os.path.join(md2, "fast", "ours__model", ".complete"), "w").close()
L._remove_hevanti_models(md2)
check("uninstall: 'fast' itself goes when nothing else is in it", not os.path.exists(os.path.join(md2, "fast")))

# settings: a read that fails for a moment (a lock) is not called damage
import builtins  # noqa: E402
sf = os.path.join(TMP, "settings_lock.json")
with open(sf, "w", encoding="utf-8") as f:
    f.write('{"course": "x"}')
real_open, calls, old_sf = builtins.open, [0], L.SETTINGS_FILE
L.SETTINGS_FILE = sf


def flaky_open(file, *a, **k):
    if str(file) == sf and calls[0] < 2:
        calls[0] += 1
        raise PermissionError("locked for a moment")
    return real_open(file, *a, **k)


builtins.open = flaky_open
try:
    got = L._settings_damaged()
finally:
    builtins.open = real_open
    L.SETTINGS_FILE = old_sf
check("settings: a lock of a moment is waited out (the good file is returned, no .corrupt copy)", got == {"course": "x"} and not os.path.exists(sf + ".corrupt"), (got, calls))

# model check: an unexpected failure is logged once; "not on disk" is not
try:
    import faster_whisper.utils as fwu  # noqa: E402
except ImportError:   # (not installed in this CI step: a stand-in with the one function model_on_disk imports)
    import types
    fwu = types.ModuleType("faster_whisper.utils")
    fwu.download_model = lambda *a, **k: None
    _fw = types.ModuleType("faster_whisper")
    _fw.utils = fwu
    sys.modules["faster_whisper"], sys.modules["faster_whisper.utils"] = _fw, fwu
logged = []
real_dm, real_se = fwu.download_model, L.save_error
L.save_error = lambda ctx: logged.append(ctx)
L._MODEL_CHECK_LOGGED.clear()
try:
    fwu.download_model = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
    L.model_on_disk("he"); L.model_on_disk("he")
    n1 = len(logged)
    fwu.download_model = lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("not there"))
    L.model_on_disk("en")
    n2 = len(logged)
finally:
    fwu.download_model, L.save_error = real_dm, real_se
check("model check: an unexpected failure is logged once, a missing model is not", n1 == 1 and n2 == 1, (n1, n2))

shutil.rmtree(TMP, ignore_errors=True)
if fails:
    print("FAILED:", "; ".join(fails))
    sys.exit(1)
print("all passed")
