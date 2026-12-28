"""The tests of tests.yml that need no Windows and no browser, on a Mac (.github/workflows/tests-mac.yml), a few at a time.

  python tools/run_mac_tests.py [--jobs N]

Each runs as it is, with the Mac side on (System/Program/hevanti_mac.py). The few in SHARED check Windows' own way of doing something
that a Mac does differently (the reason is next to each): they run with BZM_NO_MAC=1, so they still check the shared code, and
tools/test_mac.py checks the Mac's own way. A test in TWICE has one such check among many of the shared code: it runs with the Mac side on,
where only that check may fail, and once more with BZM_NO_MAC=1, where everything has to pass."""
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
          "test_hotkeys": "a Mac registers the same keys another way, and names them Control and Option",
          "test_marks": "it looks for the name of Windows' shortcut",
          "test_model_download": "it checks that a computer with no Windows has no install of the slide reader, and a Mac has one",
          "test_parts": "it runs copies of the program's files, and the Mac's own file is not one of them"}
TWICE = {"test_core": "deleting a lecture with a file of it open, no Recycle Bin: not deleted, and still whole"}   # (a Mac has a Trash, and takes a folder with an open file)
ALONE = {"test_live_loop"}     # needs the computer for itself (a lecture in real time, with a computer that is too slow on purpose)


def one(name, shared=False):
    if name in TWICE and not shared:
        _name, code, out = one(name, True)
        if code:
            return name, code, "with BZM_NO_MAC=1:\n" + out
    env = dict(os.environ, PYTHONUTF8="1", **({"BZM_NO_MAC": "1"} if name in SHARED or shared else {}))
    r = subprocess.run([sys.executable, os.path.join(HERE, "ci_step.py"), os.path.join(HERE, name + ".py")], env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = r.stdout + r.stderr
    if r.returncode and name in TWICE and not shared and re.search(r"^\s*1 failed: \[(['\"])" + re.escape(TWICE[name]) + r"\1\]\s*$", out, re.M):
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
        how = " (the shared code only: " + SHARED[name] + ")" if name in SHARED else " (twice; with the Mac side on, one check may fail: " + TWICE[name] + ")" if name in TWICE else ""
        print(("ok      " if code == 0 else "FAILED  ") + name + how, flush=True)
        if code:
            bad.append(name)
            lines = [ln for ln in out.splitlines() if re.search(r"FAIL|Error|failed|Traceback|File \"", ln)]
            print("\n".join("        " + ln[:400] for ln in lines[-25:] or out.splitlines()[-6:]), flush=True)
    print(f"\n{len(results)} tests: " + ("all passed" if not bad else f"{len(bad)} failed: {', '.join(bad)}"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
