"""The tests of tests.yml that need no Windows and no browser, on a Mac (.github/workflows/tests-mac.yml), a few at a time.

  python tools/run_mac_tests.py [--jobs N]

Each runs as it is, with the Mac side on (System/Program/hevanti_mac.py). The few in SHARED check Windows' own way of doing something
that a Mac does differently (the reason is next to each): they run with BZM_NO_MAC=1, so they still check the shared code, and
tools/test_mac.py checks the Mac's own way. A test in TWICE has a few such checks among many of the shared code: it runs with the Mac side on,
where only those checks may fail, and once more with BZM_NO_MAC=1, where everything has to pass."""
import ast
import concurrent.futures
import os
import re
import subprocess
import sys
import tempfile

NO_KEYCHAIN = "it runs with a home folder of its own, and a home folder with no keychain makes the Mac ask on the screen"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import list_tests  # noqa: E402

SHARED = {**dict.fromkeys(("test_ai_flow", "test_gemini", "test_gemini_limits", "test_quota"), NO_KEYCHAIN),
          "test_model_pins": "a Mac pins other model files (test_mac checks them)",
          "test_youtube_rect": "a Mac works in points, and has no guess when the window is not found",
          "test_live_slides": "it shows pictures on a made-up screen through mss, and a Mac photographs its real one",
          "test_parts": "it runs copies of the program's files, and the Mac's own file is not one of them"}
TWICE = {
    "test_core": ("deleting a lecture with a file of it open, no Recycle Bin: not deleted, and still whole",   # (a Mac has a Trash, and takes a folder with an open file)
                  "which speakers are the default cannot be asked: logged, and the lecture goes on without it"),   # (it takes away a package of Windows)
    "test_live_trouble": ("the speakers are muted: the window says so after a few seconds, not at once, and stops when they play again",   # (a Mac hears muted speakers too, and speaks of
                          "...and the transcript has one note of it"),                                                                      # the permission instead)
    "test_commands": ("a picture of the screen for the settings: small, in the right colours",   # (its made-up screen is given through mss)
                      "...the screen cannot be photographed: it says so")}
ALONE = {"test_live_loop"}     # needs the computer for itself (a lecture in real time, with a computer that is too slow on purpose)


def one(name, shared=False):
    if name in TWICE and not shared:
        _name, code, out = one(name, True)
        if code:
            return name, code, "FAILED with BZM_NO_MAC=1:\n" + out
    # (a crash: Python says in which line, and what was printed before it is not lost)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONFAULTHANDLER="1", PYTHONUNBUFFERED="1", **({"BZM_NO_MAC": "1"} if name in SHARED or shared else {}))
    r = subprocess.run([sys.executable, os.path.join(HERE, "ci_step.py"), os.path.join(HERE, name + ".py")], env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = r.stdout + r.stderr
    if r.returncode == 1 and name in TWICE and not shared:
        end = re.findall(r"^\s*\d+ failed: (\[.*\])\s*$", out, re.M)
        if end and set(ast.literal_eval(end[-1])) <= set(TWICE[name]):
            return name, 0, out
    return name, r.returncode, out


def main(argv):
    os.environ["TMPDIR"] = os.path.realpath(tempfile.gettempdir())   # (a Mac's temp folder is behind a link: the same folder, two names)
    jobs = int(argv[argv.index("--jobs") + 1]) if "--jobs" in argv else 3
    with open(list_tests.WORKFLOW, encoding="utf-8") as f:
        names = [t for t, _what, where in list_tests.steps(f.read()) if where != "Windows"]
    bad = []
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        results = list(pool.map(one, [n for n in names if n not in ALONE]))
    results += [one(n) for n in names if n in ALONE]
    for name, code, out in results:
        how = " (the shared code only: " + SHARED[name] + ")" if name in SHARED else " (twice; with the Mac side on, these may fail: " + "; ".join(TWICE[name]) + ")" if name in TWICE else ""
        print(("ok      " if code == 0 else "FAILED  ") + name + how, flush=True)
        if code:
            bad.append(name)
            crash = out.find("Fatal Python error")
            if crash >= 0:
                print("\n".join("        " + ln[:300] for ln in out[:crash].splitlines()[-4:] + out[crash:].splitlines()[:60]), flush=True)
                continue
            lines = [ln for ln in out.splitlines() if re.search(r"FAIL|Error|failed|Traceback|File \"", ln)]
            print("\n".join("        " + ln[:400] for ln in lines[-25:] or out.splitlines()[-6:]), flush=True)
    print(f"\n{len(results)} tests: " + ("all passed" if not bad else f"{len(bad)} failed: {', '.join(bad)}"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
