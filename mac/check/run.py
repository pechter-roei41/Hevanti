"""The whole of Hevanti on a GitHub Mac, as an app that `open` opens: run.py <work folder> <results folder>. Only for a throwaway CI machine:
the permissions are written straight into its database, as the student's click on "allow" does. An invented slide and an artificial voice only."""
import json
import pathlib
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
WORK, OUT = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()
APP, BUNDLE = WORK / "Hevanti Check.app", "io.github.hevanti.check"
CONTENT = pathlib.Path.home() / "Library/Application Support/HevantiSpike/content"
SAID = ("שלום לכולם. היום נלמד על החוק השני של ניוטון. הכוח שווה למסה כפול התאוצה, ולכן גוף כבד יותר צריך כוח גדול יותר. "
        "אחר כך נדבר על שימור אנרגיה. האנרגיה הכוללת של מערכת סגורה נשמרת. ")


def sh(*cmd, timeout=60):
    try:
        r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return -1, "timed out"


def osa(script):
    return sh("osascript", "-e", script, timeout=20)


def grant():
    requirement = re.search(r"designated => (.+)", sh("codesign", "-d", "-r-", APP)[1]).group(1)
    sh("csreq", f"-r={requirement}", "-b", WORK / "req.bin")
    hexed = (WORK / "req.bin").read_bytes().hex()
    for service in ("kTCCServiceScreenCapture", "kTCCServiceAudioCapture"):
        for db in ("/Library/Application Support/com.apple.TCC/TCC.db", pathlib.Path.home() / "Library/Application Support/com.apple.TCC/TCC.db"):
            sql = ("INSERT OR REPLACE INTO access (service, client, client_type, auth_value, auth_reason, auth_version, csreq, indirect_object_identifier, "
                   f"flags, last_modified) VALUES ('{service}', '{BUNDLE}', 0, 2, 2, 1, X'{hexed}', 'UNUSED', 0, CAST(strftime('%s','now') AS INTEGER));")
            print("grant", service, sh("sudo", "sqlite3", "-cmd", ".timeout 5000", db, sql))
    sh("sudo", "pkill", "-x", "tccd")
    time.sleep(3)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    CONTENT.mkdir(parents=True, exist_ok=True)
    (CONTENT / "main.py").write_text((HERE / "main.py").read_text(encoding="utf-8"), encoding="utf-8")
    print("build", sh("bash", HERE / "build_app.sh", WORK / "python", APP, "1", BUNDLE, timeout=300))
    grant()
    voice = "he_IL" in sh("say", "-v", "?")[1]
    print("a Hebrew voice:", voice)
    sh("say", "-v", "Carmit", "-o", WORK / "he.aiff", SAID * 6, timeout=120)
    sh("osascript", "-e", "set volume output volume 60")
    print("open", sh("open", "-n", APP, "--stdout", OUT / "stdout.txt", "--stderr", OUT / "stderr.txt", "--args", OUT, HERE.parents[1]))
    began, pressed, player = time.time(), 0, None
    while time.time() - began < 1000 and not (OUT / "result.json").exists():
        for f in sorted(OUT.glob("ask-*")):
            what = f.name[4:]
            if (OUT / f"did-{what}").exists():
                continue
            if what.startswith("picture-"):
                sh("screencapture", "-x", OUT / (what[8:] + ".png"))
            elif what == "voice":
                sh("open", "-na", "Google Chrome", "--args", f"--user-data-dir={WORK / 'chrome'}", "--no-first-run", "--no-default-browser-check",
                   "--use-mock-keychain", "--password-store=basic", "--window-size=1100,720", "--window-position=60,60", f"--app=file://{HERE / 'slide.html'}#45")
                time.sleep(6)
                player = subprocess.Popen(["afplay", str(WORK / "he.aiff")])
            elif what == "mark-key":
                print("mark", osa('tell application "System Events" to key code 46 using {control down, option down}'))
            (OUT / f"did-{what}").write_text("")
        if player and time.time() - pressed > 6:   # macOS asks once more whether the app may photograph without its own picker
            pressed = time.time()
            for process in ("UserNotificationCenter", "CoreServicesUIAgent", "replayd"):
                if osa(f'tell application "System Events" to tell process "{process}" to click button "Allow" of window 1')[0] == 0:
                    print("pressed Allow in", process, round(time.time() - began))
        if time.time() - began > 20 and sh("pgrep", "-f", APP / "Contents/MacOS")[0]:
            print("the app is gone after", round(time.time() - began), "s")
            break
        time.sleep(0.4)
    if player:
        player.kill()
    sh("screencapture", "-x", OUT / "7-end.png")
    path = OUT / "result.json" if (OUT / "result.json").exists() else OUT / "result.part"
    r = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"steps": {"the app opened": {"ok": False, "detail": ""}}}
    said, text = set(re.sub(r"[^\w\s]", "", SAID).split()), re.sub(r"[^\w\s]", "", r.get("transcript", ""))
    heard = sorted(w for w in said if w in text.split())
    r["steps"]["the lecture was transcribed"] = {"ok": len(heard) >= 0.7 * len(said) or not voice, "detail": f"{len(heard)} of {len(said)} different words" + ("" if voice else " (no Hebrew voice here)")}
    slides = " ".join((r.get("slides_text") or {}).values())
    r["steps"]["the slides were read"] = {"ok": "ניוטון" in slides and "energy" in slides, "detail": slides[:300]}
    r["steps"]["the app ended by itself"] = {"ok": (OUT / "result.json").exists(), "detail": ""}
    bad = 0
    for name, s in r["steps"].items():
        bad += not s["ok"]
        print("PASS" if s["ok"] else "FAIL", name, "|", s["detail"])
    print("permissions", r.get("permissions"), "\nerror log:", r.get("error_log"), "\n---- transcript\n" + r.get("transcript", ""))
    for n in ("stdout.txt", "stderr.txt"):
        print("----", n, "\n" + (OUT / n).read_text(encoding="utf-8", errors="replace")[-3500:] if (OUT / n).exists() else "none")
    return 1 if bad else 0


sys.exit(main())
