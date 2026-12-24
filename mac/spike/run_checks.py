"""Runs the nine checks of the spike on a GitHub Mac: run_checks.py <work folder> <results folder>.
Only for a throwaway CI machine: it writes permissions straight into the Mac's database, which needs SIP off.
The app is always opened with `open`, as a student opens it, so macOS judges the app and not GitHub's agent."""
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import time
import wave

import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
WORK, RESULTS = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()
CONTENT = pathlib.Path.home() / "Library/Application Support/HevantiSpike/content"
PYDIR = WORK / "python"
APP = WORK / "apps/Hevanti Spike.app"
BUNDLE = "io.github.hevanti.spike"
LIMIT = 60
MAJOR = int(subprocess.run(["sw_vers", "-productVersion"], capture_output=True, text=True).stdout.split(".")[0])
CHECKS = {}
RESULTS.mkdir(parents=True, exist_ok=True)


def sh(*cmd, timeout=60, **kw):
    try:
        r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout, **kw)
        return r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return -1, "timed out"


def say(*a):
    print(*a, flush=True)


def record(number, name, status, **detail):
    """status: passed / failed / not tested"""
    CHECKS.setdefault(str(number), []).append({"name": name, "status": status, **detail})
    say(f"[{number}] {name}: {status} {json.dumps(detail, ensure_ascii=False, default=str)[:900]}")
    (RESULTS / "results.json").write_text(json.dumps(CHECKS, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def picture(name):
    path = RESULTS / f"{name}.png"
    sh("screencapture", "-x", path, timeout=20)
    return path


def osa(script, timeout=20):
    return sh("osascript", "-e", script, timeout=timeout)


def start(name, mode, *args, app=APP):
    out = RESULTS / name
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    code, text = sh("open", "-n", app, "--stdout", out / "stdout.txt", "--stderr", out / "stderr.txt", "--args", out, mode, *args)
    if code:
        (out / "open.txt").write_text(text)
    return out


def kill(out):
    try:
        os.kill(int((out / "pid").read_text()), signal.SIGKILL)
    except (OSError, ValueError):
        pass


def wait_result(out, limit=LIMIT, during=None):
    end = time.time() + limit
    began = time.time()
    while time.time() < end:
        if (out / "result.json").exists():
            return json.loads((out / "result.json").read_text(encoding="utf-8"))
        if during and time.time() - began > 6:
            picture(during)
            during = None
        time.sleep(0.3)
    picture(out.name + "-stuck")
    kill(out)
    where = (out / "log.txt").read_text(encoding="utf-8") if (out / "log.txt").exists() else "the program never started"
    return {"ok": False, "why": f"stuck, ended after {limit} s", "log": where[-600:]}


def app_run(name, mode, *args, app=APP, during=None):
    return wait_result(start(name, mode, *args, app=app), during=during)


# ---------- building and permissions

def build(app, build_id, bundle=BUNDLE, identity="-"):
    code, text = sh("bash", HERE / "build_app.sh", PYDIR, app, build_id, bundle, identity, timeout=300)
    say(f"build {build_id} {bundle}: {code} {text[-500:]}")
    return code == 0


def cdhash(app):
    m = re.search(r"CDHash=(\w+)", sh("codesign", "-dvvv", app)[1])
    return m and m.group(1)


def user_tcc():
    old = pathlib.Path.home() / "Library/Application Support/com.apple.TCC/TCC.db"
    if MAJOR < 27:
        return str(old)
    # macOS 27 moved the user's database (found the way GitHub's own image script finds it)
    _, found = sh("sudo", "find", "/private/var/containers/Data/ProtectedSystem", "-type", "f", "-path",
                  "*/Data/Library/Application Support/com.apple.TCC/TCC.db")
    dbs = [x for x in found.splitlines() if x.endswith("TCC.db")]
    _, opened = sh("sudo", "lsof", "-c", "tccd", "-Fn")
    active = [d for d in dbs if "n" + d in opened.splitlines()]
    return (active or dbs or [str(old)])[0]


def grant(app, bundle, *services):
    """What the student's click on "allow" writes: this bundle, tied to the app's own signature requirement."""
    text = sh("codesign", "-d", "-r-", app)[1]
    requirement = re.search(r"designated => (.+)", text).group(1)
    blob = WORK / "req.bin"
    sh("csreq", f"-r={requirement}", "-b", blob)
    hexed = blob.read_bytes().hex()
    answers = []
    for service in services:
        for db in ("/Library/Application Support/com.apple.TCC/TCC.db", user_tcc()):
            sql = ("INSERT OR REPLACE INTO access (service, client, client_type, auth_value, auth_reason, auth_version, csreq, "
                   "indirect_object_identifier, flags, last_modified) VALUES "
                   f"('{service}', '{bundle}', 0, 2, 2, 1, X'{hexed}', 'UNUSED', 0, CAST(strftime('%s','now') AS INTEGER));")
            answers.append(sh("sudo", "sqlite3", "-cmd", ".timeout 5000", db, sql))
    sh("sudo", "pkill", "-x", "tccd")
    time.sleep(3)
    say("grant:", requirement, answers)
    return requirement


def press_allow(name):
    """macOS 15+ also asks whether the app may capture without the system's own picker. Presses its "Allow", as the student would."""
    answers = []
    for process in ("UserNotificationCenter", "CoreServicesUIAgent", "replayd"):
        answers.append(osa(f'tell application "System Events" to tell process "{process}" to click button "Allow" of window 1'))
        if answers[-1][0] == 0:
            break
    time.sleep(2)
    picture(name)
    plist = pathlib.Path.home() / "Library/Group Containers/group.com.apple.replayd/ScreenCaptureApprovals.plist"
    return {"pressed": answers[-1][0] == 0, "answers": answers, "approvals": sh("plutil", "-p", plist)[1]}


# ---------- the lecture on the screen

def chrome(full):
    profile = WORK / f"chrome-{'full' if full else 'window'}"
    size = ["--start-fullscreen"] if full else ["--window-size=1000,640", "--window-position=300,120"]
    sh("open", "-na", "Google Chrome", "--args", f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
       "--use-mock-keychain", "--password-store=basic", *size, f"--app=file://{HERE / 'slide.html'}")
    time.sleep(8)


def close_chrome():
    sh("pkill", "-f", f"user-data-dir={WORK}")
    time.sleep(2)


def count(path, test):
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    return test(a[..., 0], a[..., 1], a[..., 2])


def slide_visible(path):
    """The four coloured corners of the made-up slide, each in its own corner."""
    if not path.exists():
        return False, "no picture"
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    h, w = a.shape[:2]
    half = {"red": a[:h // 2, :w // 2], "green": a[:h // 2, w // 2:], "blue": a[h // 2:, :w // 2], "yellow": a[h // 2:, w // 2:]}
    rule = {"red": lambda r, g, b: (r > 150) & (g < 90) & (b < 90), "green": lambda r, g, b: (g > 120) & (r < 130) & (b < 110),
            "blue": lambda r, g, b: (b > 150) & (r < 100) & (g < 100), "yellow": lambda r, g, b: (r > 180) & (g > 170) & (b < 130)}
    share = {k: round(float(rule[k](v[..., 0], v[..., 1], v[..., 2]).mean()), 3) for k, v in half.items()}
    return min(share.values()) > 0.04, share


def panel_pixels(path):
    return int(count(path, lambda r, g, b: (r > 190) & (g < 110) & (b > 150)).sum())


# ---------- the checks

def check1():
    ok = build(APP, "1")
    out = app_run("1-hello", "hello") if ok else {"ok": False, "why": "build failed"}
    record(1, "builds with Python inside, ad-hoc signed, opens", "passed" if ok and out.get("ok") else "failed", result=out,
           cdhash=cdhash(APP), megabytes=round(sum(f.stat().st_size for f in APP.rglob("*") if f.is_file()) / 1e6))
    return ok and out.get("ok")


def take_shot(name, app=APP, during=None):
    out = app_run(name, "shot", app=app, during=during)
    seen, colours = slide_visible(RESULTS / name / "window.png")
    return bool(out.get("ok") and seen), {"result": out, "colours": colours}


def check2():
    chrome(full=False)
    picture("2-screen")
    ok, detail = take_shot("2-shot", during="2-screen-while-capturing")
    picture("2-screen-after")
    record(2, "captures the slide's window (permission only)", "passed" if ok else "failed", **detail)
    if MAJOR >= 15:
        pressed = press_allow("2-after-allow")
        again, detail = take_shot("2-shot-approved")
        record(2, "captures the slide's window, after Allow in the second question (if it was asked)", "passed" if again else "failed",
               allow=pressed, **detail)
        ok = ok or again
    old = app_run("2-legacy", "legacy")
    seen, colours = slide_visible(RESULTS / "2-legacy/legacy.png")
    record(2, "for comparison: the old call that mss uses", "passed" if old.get("ok") and sum(
        v > 0.01 for v in (colours.values() if isinstance(colours, dict) else [])) == 4 else "failed", result=old, colours=colours)
    press_allow("2-after-legacy")
    close_chrome()
    return ok


def make_tone():
    rate, path = 48000, WORK / "tone.wav"
    t = np.arange(rate * 40) / rate
    f = np.where((t * 2).astype(int) % 2 == 0, 700, 1100)
    x = (0.4 * np.sin(2 * np.pi * f * t) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate)
        w.writeframes(x.tobytes())
    return path


def with_tone(name, mode, app=APP):
    player = subprocess.Popen(["afplay", str(make_tone())], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    time.sleep(2)
    playing = player.poll() is None
    out = app_run(name, mode, app=app)
    player.kill()
    out["sound_was_playing"] = playing
    return out


def try_sound(where):
    good = None
    for mode, label in (("tap", "direct capture of the computer's output"), ("sckaudio", "ScreenCaptureKit sound")):
        out = with_tone(f"3-{mode}-{where}", mode)
        record(3, f"{label}, {where}", "passed" if out.get("ok") else "failed", result=out)
        if MAJOR >= 15 and mode == "sckaudio":
            press_allow("3-after-sckaudio")
        if out.get("ok") and not good:
            good = mode
    return good


def check3():
    (RESULTS / "audio-devices.txt").write_text(sh("system_profiler", "SPAudioDataType")[1])
    sh("osascript", "-e", "set volume output volume 50")
    good = try_sound("the Mac's own output")
    if good:
        return good
    code, text = sh("brew", "install", "--cask", "blackhole-2ch", timeout=240)
    sh("sudo", "killall", "coreaudiod")
    time.sleep(5)
    switched = sh("SwitchAudioSource", "-t", "output", "-s", "BlackHole 2ch")
    say("virtual sound card:", code, text[-300:], switched)
    (RESULTS / "audio-devices-virtual.txt").write_text(sh("system_profiler", "SPAudioDataType")[1])
    return try_sound("a virtual sound card")


def text_seen(path, wanted):
    return find_text(path, wanted) is not None


def check4_5(kind="early"):
    """kind: when the page inside the window is made (see panel() in main.py). Passes only when the page's own text is on the screen."""
    out = start(f"4-panel-{kind}", "panel", kind)
    name4 = f"floating window with its text over a full-screen browser, page made {kind}"
    name5 = f"shortcut while another app is active, page made {kind}"
    began = time.time()
    while not (out / "ready").exists() and time.time() - began < 20:
        time.sleep(0.2)
    if not (out / "ready").exists():
        why = (out / "log.txt").read_text() if (out / "log.txt").exists() else "never started"
        record(4, name4, "failed", why=why)
        record(5, name5, "failed", why="the panel did not start")
        kill(out)
        return
    chrome(full=True)
    osa('tell application "System Events" to tell process "Google Chrome" to set frontmost to true')
    full = 'tell application "System Events" to tell process "Google Chrome" to get value of attribute "AXFullScreen" of window 1'
    if "true" not in osa(full)[1]:
        osa('tell application "System Events" to tell process "Google Chrome" to set value of attribute "AXFullScreen" of window 1 to true')
        time.sleep(4)
    is_full = osa(full)[1]
    front = 'tell application "System Events" to get name of first process whose frontmost is true'
    before = panel_pixels(picture(f"4-before-{kind}"))
    (out / "show").write_text("")
    time.sleep(3)
    # The word is typed too, because Apple's text reading may not know Hebrew
    osa('tell application "System Events" to keystroke "hevanti 123"')
    time.sleep(2)
    seen = picture(f"4-panel-over-full-screen-{kind}")
    text = text_seen(seen, "hevanti")
    late_text = text
    if not text:   # slow, or never?
        time.sleep(10)
        late_text = text_seen(picture(f"4-ten-seconds-later-{kind}"), "hevanti")
    (out / "look").write_text("")
    time.sleep(3)
    shown, active = panel_pixels(seen), osa(front)[1]
    slide, colours = slide_visible(seen)
    over = before < 200 < 3000 < shown and "true" in is_full and slide
    record(4, name4, "passed" if over and text else "failed", window_over_full_screen=over, text_seen=text,
           text_seen_ten_seconds_later=late_text, active_app=active, slide=colours, log=(out / "log.txt").read_text())
    (out / "hide").write_text("")
    time.sleep(1.5)
    before, active = panel_pixels(picture(f"5-before-{kind}")), osa(front)[1]
    key = osa('tell application "System Events" to key code 12 using {control down, option down}')
    time.sleep(3)
    seen = picture(f"5-after-shortcut-{kind}")
    shown, text = panel_pixels(seen), text_seen(seen, "hevanti")
    record(5, name5, "passed" if before < 200 < 3000 < shown and "Chrome" in active else "failed", active_app_before=active,
           active_app_after=osa(front)[1], text_seen=text, key_sent=key, log=(out / "log.txt").read_text())
    (out / "quit").write_text("")
    time.sleep(2)
    kill(out)
    close_chrome()


def check_blank():
    """Why is the page blank on macOS 27? Apple's own browser first, then our window in a few forms. No full screen, no typing."""
    sh("open", "-a", "Safari", HERE / "slide.html")
    time.sleep(12)
    seen, colours = slide_visible(picture("b-safari"))
    record("b", "Apple's own browser shows the slide", "passed" if seen else "failed", colours=colours)
    sh("pkill", "-x", "Safari")
    time.sleep(2)
    for kind in ("plain", "whole", "nudge"):
        out = start(f"b-{kind}", "panel", kind)
        began = time.time()
        while not (out / "ready").exists() and time.time() - began < 20:
            time.sleep(0.2)
        (out / "show").write_text("")
        time.sleep(6)
        text = text_seen(picture(f"b-{kind}"), "page text")
        (out / "look").write_text("")
        time.sleep(3)
        record("b", f"our window shows its page: {kind}", "passed" if text else "failed", log=(out / "log.txt").read_text())
        (out / "quit").write_text("")
        time.sleep(2)
        kill(out)


def check6():
    save = app_run("6-save", "keychain", "save")
    read = app_run("6-read", "keychain", "read")
    ok = save.get("ok") and read.get("ok") and save.get("digest") == read.get("digest")
    return ok, save, read


def words(text):
    return re.sub(r"[^\w\s]", "", text).split()


def errors(want, got):
    a, b = words(want), words(got)
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1], len(a)


def check7():
    text = "שלום לכולם. היום נלמד על החוק השני של ניוטון. הכוח שווה למסה כפול התאוצה, ולכן גוף כבד יותר צריך כוח גדול יותר."
    voices = sh("say", "-v", "?")[1]
    (RESULTS / "voices-hebrew.txt").write_text("\n".join(v for v in voices.splitlines() if "he_IL" in v) or "none")
    model = WORK / "ggml-model.bin"
    if "he_IL" not in voices or not model.exists():
        record(7, "Hebrew transcription", "not tested", why="no Hebrew voice" if model.exists() else "no model")
        return
    sh("say", "-v", "Carmit", "-o", WORK / "he.aiff", text)
    sound = RESULTS / "hebrew.wav"
    sh("afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", WORK / "he.aiff", sound)
    for kind in ("gpu", "cpu"):
        out = app_run(f"7-stt-{kind}", "stt", model, sound, kind)
        wrong, total = errors(text, out.get("text", ""))
        record(7, f"Hebrew transcription, {kind}", "passed" if out.get("ok") and wrong / total <= 0.2 else "failed", result=out,
               wrong_words=wrong, words=total, said=text)


def check8(sound_mode, saved):
    before = cdhash(APP)
    (CONTENT / "version.txt").write_text("2\n")
    with open(CONTENT / "main.py", "a", encoding="utf-8") as f:
        f.write("\n# version 2 of the content\n")
    chrome(full=False)
    shot, detail = take_shot("8-shot")
    sound = with_tone("8-sound", sound_mode) if sound_mode else None
    read = app_run("8-keychain", "keychain", "read")
    parts = {"screen": shot, "sound": sound.get("ok") if sound else "not tested",
             "keychain": bool(read.get("ok") and read.get("digest") == saved.get("digest"))}
    same = before == cdhash(APP) and detail["result"].get("content_version") == "2"
    status = "failed" if not (same and shot and parts["sound"] is not False) else "passed" if sound else "not tested"
    record(8, "content replaced, shell untouched: the permissions stay", status, parts=parts, same_signature=same,
           shot=detail, sound=sound, keychain=read)

    # The other side: what a new ad-hoc shell does to the permissions
    build(APP, "2")
    out = app_run("8-new-shell", "hello")
    record("8b", "extra: a new ad-hoc shell keeps the permissions", "passed" if out.get("permissions", {}).get("screen") else "failed",
           result=out, cdhash_before=before, cdhash_after=cdhash(APP))

    # And a free certificate of our own (no Apple account): the same name and certificate in every build
    keychain, bundle = WORK / "own.keychain-db", BUNDLE + ".own"
    conf = WORK / "cert.cnf"
    conf.write_text("[req]\ndistinguished_name=d\nx509_extensions=e\nprompt=no\n[d]\nCN=Hevanti Spike Own\n[e]\n"
                    "basicConstraints=critical,CA:false\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=critical,codeSigning\n")
    steps = [sh("/usr/bin/openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "30", "-config", conf, "-keyout",
                WORK / "own.key", "-out", WORK / "own.crt"),
             sh("/usr/bin/openssl", "pkcs12", "-export", "-inkey", WORK / "own.key", "-in", WORK / "own.crt", "-out", WORK / "own.p12",
                "-passout", "pass:spike"),
             sh("security", "create-keychain", "-p", "spike", keychain), sh("security", "unlock-keychain", "-p", "spike", keychain),
             sh("security", "import", WORK / "own.p12", "-k", keychain, "-P", "spike", "-T", "/usr/bin/codesign"),
             sh("security", "set-key-partition-list", "-S", "apple-tool:,apple:,codesign:", "-s", "-k", "spike", keychain)]
    login = pathlib.Path.home() / "Library/Keychains/login.keychain-db"
    sh("security", "list-keychains", "-d", "user", "-s", login, keychain)
    fingerprint = re.sub(r".*=|:", "", sh("/usr/bin/openssl", "x509", "-in", WORK / "own.crt", "-noout", "-fingerprint", "-sha1")[1])
    app = WORK / "apps/Hevanti Spike Own.app"
    if not build(app, "1", bundle, fingerprint):
        record("8c", "extra: a new shell signed with our own free certificate keeps the permissions", "not tested",
               steps=[s[1][-200:] for s in steps])
    else:
        requirement = grant(app, bundle, "kTCCServiceScreenCapture", "kTCCServiceAudioCapture")
        first, old = app_run("8-own-1", "hello", app=app), cdhash(app)
        build(app, "2", bundle, fingerprint)
        second, _ = take_shot("8-own-2", app=app)
        out = json.loads((RESULTS / "8-own-2/result.json").read_text()) if (RESULTS / "8-own-2/result.json").exists() else {}
        record("8c", "extra: a new shell signed with our own free certificate keeps the permissions",
               "passed" if first.get("permissions", {}).get("screen") and second and old != cdhash(app) else "failed",
               requirement=requirement, first=first, after_new_shell=out)
    close_chrome()


def find_text(path, wanted):
    """The middle of a text in a screenshot (Apple's own text reading), in screen points."""
    import Vision
    from Foundation import NSURL
    request = Vision.VNRecognizeTextRequest.alloc().init()
    handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(NSURL.fileURLWithPath_(str(path)), None)
    handler.performRequests_error_([request], None)
    w, h = Image.open(path).size
    for r in request.results() or []:
        if wanted in str(r.topCandidates_(1)[0].string()):
            box = r.boundingBox()
            return [int((box.origin.x + box.size.width / 2) * w), int((1 - box.origin.y - box.size.height / 2) * h)]
    return None


def dialog_text(process):
    return osa(f'tell application "System Events" to tell process "{process}" to get entire contents of window 1', 30)[1][-3000:]


def check9():
    press_allow("9-screen-clean")   # a question left from the checks before would cover the settings
    status = sh("spctl", "--status")[1]
    say("Gatekeeper:", status)
    if "enabled" not in status:
        say("turning Gatekeeper on, as on a student's Mac:", sh("sudo", "spctl", "--global-enable"))
        status = sh("spctl", "--status")[1]
    app = WORK / "apps9/Hevanti Spike.app"
    app.parent.mkdir(exist_ok=True)
    build(app, "9")
    archive = WORK / "Hevanti-Mac.zip"
    sh("ditto", "-c", "-k", "--keepParent", app, archive, timeout=120)
    downloads = pathlib.Path.home() / "Downloads"
    copy = downloads / "Hevanti Spike.app"
    shutil.rmtree(copy, ignore_errors=True)
    sh("ditto", "-x", "-k", archive, downloads, timeout=120)
    mark = f"0083;{int(time.time()):x};Safari;5C5F9A60-0000-4000-8000-000000000001"
    sh("xattr", "-r", "-w", "com.apple.quarantine", mark, copy)
    verdict = sh("spctl", "-a", "-vv", copy)
    out = start("9-first-open", "hello", app=copy)
    time.sleep(10)
    picture("9a-first-open")
    texts = {"first": dialog_text("CoreServicesUIAgent")}
    ran = (out / "result.json").exists()
    buttons = osa('tell application "System Events" to tell process "CoreServicesUIAgent" to get name of every button of window 1')[1]
    for name in ("Done", "OK"):
        if name in buttons:
            osa(f'tell application "System Events" to tell process "CoreServicesUIAgent" to click button "{name}" of window 1')
            break
    time.sleep(2)
    sh("open", "x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Security")
    time.sleep(8)
    picture("9b-settings-open-anyway")
    # System Settings does not name its buttons for scripts, so the button is found by reading the picture
    where = find_text(RESULTS / "9b-settings-open-anyway.png", "Open Any") or [798, 413]   # (seen there on macOS 27)
    clicked = osa(f'tell application "System Events" to click at {{{where[0]}, {where[1]}}}')
    time.sleep(5)
    picture("9d-after-open-anyway")
    texts["second"] = dialog_text("CoreServicesUIAgent")
    texts["pressed"] = osa('tell application "System Events" to tell process "CoreServicesUIAgent" to click button "Open Anyway" of window 1')
    time.sleep(4)
    picture("9e-after-second-question")   # (a password is asked here; the check stops)
    record(9, "first open after a download", "see pictures" if "enabled" in status and not ran else "failed" if "enabled" in status
           else "not tested", gatekeeper=status, verdict=verdict, ran_without_asking=ran, buttons=buttons, open_anyway=[where, clicked],
           texts=texts)
    kill(out)


def guarded(number, name, fn, *args):
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001 - one check that breaks does not stop the next
        record(number, name, "failed", why=f"the check itself broke: {type(e).__name__}: {e}")


def main():
    CONTENT.parent.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(CONTENT, ignore_errors=True)
    shutil.copytree(HERE / "content", CONTENT)
    say(sh("sw_vers")[1], "|", sh("sysctl", "-n", "machdep.cpu.brand_string", "hw.memsize", "hw.ncpu")[1], "|", sh("csrutil", "status")[1])
    # Chrome came to this machine with a download mark, and its own "are you sure" covered the slide (seen on 24.12.2026)
    sh("sudo", "xattr", "-dr", "com.apple.quarantine", "/Applications/Google Chrome.app", timeout=120)
    if "blank" in sys.argv[3:]:
        if guarded(1, "the app opens", check1):
            guarded("b", "blank page", check_blank)
    elif guarded(1, "the app opens", check1):
        ok6 = guarded(6, "keychain", check6) or (False, {}, {})
        guarded(2, "permission", grant, APP, BUNDLE, "kTCCServiceScreenCapture", "kTCCServiceAudioCapture")
        guarded(2, "screenshot", check2)
        sound = guarded(3, "sound", check3)
        guarded(4, "panel", check4_5, "early")
        guarded(4, "panel", check4_5, "late")
        guarded(7, "transcription", check7)
        guarded(8, "content update", check8, sound, ok6[1])
        # The new ad-hoc shell of 8b is a different program for the keychain, so the first shell comes back for the deletion
        guarded(6, "first shell again", build, APP, "1")
        gone = guarded(6, "keychain", app_run, "6-delete", "keychain", "delete") or {}
        record(6, "a secret in the Mac's keychain: saved, read by a new run, deleted", "passed" if ok6[0] and gone.get("ok") else "failed",
               save=ok6[1], read=ok6[2], delete=gone)
    if "blank" not in sys.argv[3:]:
        guarded(9, "first open after a download", check9)
    lines = [f"## macOS {sh('sw_vers', '-productVersion')[1]}", "", "| # | check | result |", "|---|---|---|"]
    lines += [f"| {n} | {c['name']} | {c['status']} |" for n, items in sorted(CHECKS.items()) for c in items]
    table = "\n".join(lines) + "\n"
    (RESULTS / "summary.md").write_text(table, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(table)
    say(table)


main()
