"""The list of tests in docs/testing.md, made from .github/workflows/tests.yml (the step names there say what each test checks).

  python tools/list_tests.py           # prints the table, exits 1 when docs/testing.md has another one
  python tools/list_tests.py --write   # puts it in docs/testing.md, between the two "tests:" markers

tools/test_release_files.py runs the check, so a test added to CI without the list fails CI until --write is run.
Reads files only; no YAML package needed (the steps are plain "- name: / if: / run:" blocks)."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "tests.yml")
DOC = os.path.join(ROOT, "docs", "testing.md")
START, END = "<!-- tests:start (made by tools/list_tests.py --write) -->", "<!-- tests:end -->"


def steps(text):
    """[(test name, what it checks, where)] in the workflow's order; where = "Windows" or "Windows, Linux"."""
    out, seen = [], set()
    for block in re.split(r"(?m)^      - ", text)[1:]:
        name = re.match(r"name: (.+)", block)
        tests = re.findall(r"tools/(?:ci_step\.py tools/)?(test_\w+)\.py", block)
        if not name or not tests:
            continue
        cond = re.search(r"(?m)^        if: (.+)$", block)
        where = "Windows" if cond and "runner.os == 'Windows'" in cond.group(1) else "Windows, Linux"
        for t in tests:
            if t not in seen:
                seen.add(t)
                out.append((t, name.group(1).strip(), where))
    return out


def table(rows):
    lines = [START, "", f"{len(rows)} tests in CI:", "", "| test | what it checks | runs on |", "|---|---|---|"]
    lines += [f"| `{t}` | {what.replace('|', '/')} | {where} |" for t, what, where in rows]
    return "\n".join(lines + ["", END])


def main(argv):
    with open(WORKFLOW, encoding="utf-8") as f:
        want = table(steps(f.read()))
    with open(DOC, encoding="utf-8") as f:
        doc = f.read()
    m = re.search(re.escape(START) + r".*?" + re.escape(END), doc, re.S)
    if "--write" in argv:
        if not m:
            sys.exit("docs/testing.md has no tests: markers")
        with open(DOC, "w", encoding="utf-8", newline="") as f:
            f.write(doc[:m.start()] + want + doc[m.end():])
        print("docs/testing.md: the list is up to date")
        return 0
    print(want)
    same = bool(m) and m.group(0).replace("\r\n", "\n") == want
    if not same:
        print("\ndocs/testing.md has another list: run  python tools/list_tests.py --write", file=sys.stderr)
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
