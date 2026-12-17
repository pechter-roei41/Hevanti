"""One test in CI, with a time limit, and a line for the run's summary page.

  python tools/ci_step.py tools/test_core.py [--timeout SECONDS]

Runs the test with this Python. Past the limit (default 300 s) the test and everything it started (a browser, a test copy of
Hevanti) are ended, and the step fails with "timed out", so a test that hangs cannot eat the job's 25 minutes in silence.
Each test adds a row to the job's summary page (GITHUB_STEP_SUMMARY: passed / failed / timed out, and the seconds), and the
workflow runs every test step even after one failed, so one failure does not hide the rest. Locally it just runs the test."""
import os
import subprocess
import sys
import time

DEFAULT_S = 300


def end_tree(p):
    """The test and every process it started."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.killpg(p.pid, 9)
        except OSError:
            p.kill()


def summary_row(name, state, secs):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    first = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", encoding="utf-8") as f:
        if first:
            f.write("| | test | seconds |\n|---|---|---:|\n")
        f.write(f"| {state} | `{name}` | {secs:.0f} |\n")


def main(argv):
    if not argv or argv[0].startswith("-"):
        sys.exit(__doc__)
    test, limit = argv[0], DEFAULT_S
    if "--timeout" in argv:
        limit = float(argv[argv.index("--timeout") + 1])
    name = os.path.splitext(os.path.basename(test))[0]
    t0 = time.monotonic()
    kw = {"start_new_session": True} if os.name != "nt" else {}
    p = subprocess.Popen([sys.executable, test], **kw)
    try:
        code = p.wait(timeout=limit)
    except subprocess.TimeoutExpired:
        end_tree(p)
        p.wait()
        secs = time.monotonic() - t0
        print(f"\n{name}: timed out after {limit:.0f} s (ended with everything it started)", flush=True)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name} timed out::over {limit:.0f} s")
        summary_row(name, "⏱ timed out", secs)
        return 1
    secs = time.monotonic() - t0
    summary_row(name, "✅" if code == 0 else "❌", secs)
    print(f"\n{name}: {'passed' if code == 0 else 'failed (exit %d)' % code} in {secs:.0f} s", flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
