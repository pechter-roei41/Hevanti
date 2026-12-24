"""The files a release is made of (29.11.2026): one version number everywhere it is written, and
the downloads of the installers pinned by SHA-256 in the same way in every place that makes them (get_python.ps1, install_ocr.ps1,
release.yml). Reads files only: no network, nothing is built.   python tools/test_release_files.py"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:400]))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


def txt(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


py = txt("System", "Program", "live_transcribe.py")
ver = re.search(r'^VERSION = "([^"]+)"', py, re.M).group(1)
vdate = re.search(r'^VERSION_DATE = "([^"]+)"', py, re.M).group(1)
vt = txt("System", "VERSION.txt")
iss = txt("installer", "hevanti.iss")
rel = txt(".github", "workflows", "release.yml")
gp = txt("System", "get_python.ps1")
ocr = txt("System", "install_ocr.ps1")

# 1. one version number
check("the version is written like 2.24 (numbers and a dot)", re.fullmatch(r"\d+\.\d+", ver), ver)
d, m, y = vdate.split(".")
check("the date of the version is a real date, written day.month.year", len(y) == 4 and 1 <= int(m) <= 12 and 1 <= int(d) <= 31, vdate)
check("installer/hevanti.iss: AppVersion is the version", re.search(r'#define AppVersion "([^"]+)"', iss).group(1) == ver, re.search(r'#define AppVersion "([^"]+)"', iss).group(1))
check("installer/hevanti.iss: the comment line names the version", f"/DAppVersion={ver} " in iss)
check("System/VERSION.txt: the title line is the version", txt("System", "VERSION.txt").splitlines()[0].endswith(f"גרסה {ver}"), vt.splitlines()[0])
check("System/VERSION.txt: the date is the date of the version", vt.splitlines()[2].strip() == f"תאריך: {y}-{m}-{d}", vt.splitlines()[2])
heads = re.findall(r"^מה חדש ב-(\d+\.\d+)$", vt, re.M)
check("System/VERSION.txt: the newest 'what's new' block is this version", heads and heads[0] == ver, heads[:3])
check("System/VERSION.txt: the blocks are newest first, no version twice",
      heads == sorted(heads, key=lambda v: [int(x) for x in v.split(".")], reverse=True) and len(heads) == len(set(heads)), heads[:6])
check("README.txt names the version", f"גרסה {ver}" in txt("README.txt"))
vtl = re.search(r"Hevanti-Setup\.exe` (\d+\.\d+) on VirusTotal", txt("README.md"))
check("README.md: the virus scan line is for this version or an earlier one (it is written only after a new scan), never a later one",
      vtl and [int(x) for x in vtl.group(1).split(".")] <= [int(x) for x in ver.split(".")], vtl and vtl.group(1))
check("the release builds the installer with the version of live_transcribe.py (not a number of its own)",
      "'^VERSION = \"(.+)\"'" in rel and "/DAppVersion=$ver" in rel)

# 2. the release workflow
check("a tag v* starts the release", re.search(r'tags: \["v\*"\]', rel) is not None)
check("every test runs first: the ZIP waits for them, the installer waits for the ZIP",
      "uses: ./.github/workflows/tests.yml" in rel and re.search(r"zip:\n\s+needs: tests", rel) and re.search(r"setup:\n\s+runs-on: windows-latest\n\s+needs: zip", rel))
check("the installer is installed on a clean machine before it is attached to the release",
      rel.index("smoke_install.ps1") < rel.index("gh release upload \"$env:TAG\" $f --clobber"))
check("the packages of the installer are installed from the pinned file only (--require-hashes)", "--require-hashes" in rel and "System/requirements.txt" in rel)

# 3. the pinned downloads: the same number in every place that fetches the file
embed_ps = re.search(r"\$embedSha = '([0-9A-F]{64})'", gp)
pip_ps = re.search(r"\$getPipSha = '([0-9A-F]{64})'", gp)
check("get_python.ps1: both pins are SHA-256 (64 hex characters)", embed_ps and pip_ps)
embed_yml = re.search(r'echo "([0-9a-f]{64})  embed\.zip" \| sha256sum -c', rel)
pip_yml = re.search(r'echo "([0-9a-f]{64})  get-pip\.py" \| sha256sum -c', rel)
check("release.yml checks the Python and get-pip downloads of the ZIP", embed_yml and pip_yml)
check("the Python download has the same SHA-256 in release.yml and in get_python.ps1", embed_ps and embed_yml and embed_ps.group(1).lower() == embed_yml.group(1))
check("the get-pip download has the same SHA-256 in release.yml and in get_python.ps1", pip_ps and pip_yml and pip_ps.group(1).lower() == pip_yml.group(1))
pyver = re.search(r"\$ver = '([0-9.]+)'", gp).group(1)
check("the same Python version (and no other) in release.yml as in get_python.ps1",
      set(re.findall(r"python-([0-9.]+)-embed-amd64\.zip", rel)) == {pyver}, (pyver, re.findall(r"python-([0-9.]+)-embed", rel)))
gp_url = re.search(r"\$getPipUrl = '([^']+)'", gp).group(1)
check("get-pip is fetched from a fixed version of its project (a tag in the address), here and in release.yml",
      re.search(r"/get-pip/[0-9.]+/", gp_url) and gp_url in rel, gp_url)
# the installer job (Windows) fetches the same two files: pinned address, and the same hashes checked
setup_job = rel[rel.index("  setup:"):]
check("the installer job fetches get-pip from the same fixed address as the ZIP job (not bootstrap.pypa.io, which is always the newest)",
      gp_url in setup_job and "bootstrap.pypa.io" not in rel, gp_url)
check("the installer job checks both downloads against the same SHA-256 as the ZIP job",
      all(h in setup_job for h in (embed_yml.group(1), pip_yml.group(1))) and setup_job.count("Get-FileHash") >= 2 and "is not the pinned file" in setup_job)
check("...and the check comes before the installer folder is built from them",
      setup_job.index("Get-FileHash") < setup_job.index("build_setup_dir.py"))
# installer-smoke builds the installer the way the release does (found 17.12.2026: it took the newest get-pip from bootstrap.pypa.io
# and checked nothing, so a Python or get-pip change of the release was never what the smoke test installed)
smoke = txt(".github", "workflows", "installer-smoke.yml")
check("installer-smoke: the same Python version, the same get-pip address, no bootstrap.pypa.io",
      set(re.findall(r"python-([0-9.]+)-embed-amd64\.zip", smoke)) == {pyver} and gp_url in smoke and "bootstrap.pypa.io" not in smoke,
      (re.findall(r"python-([0-9.]+)-embed", smoke), gp_url in smoke))
check("installer-smoke: both downloads checked against the release's SHA-256, before the folder is built",
      all(h in smoke for h in (embed_yml.group(1), pip_yml.group(1))) and smoke.count("Get-FileHash embed.zip") == 1
      and smoke.index("Get-FileHash") < smoke.index("python tools/build_setup_dir.py"))
check("installer-smoke runs when the packages, the pinned Python or the version change, also on a pull request",
      all(smoke.count(f'"{f}"') == 2 for f in ("System/requirements.txt", "System/get_python.ps1", "System/VERSION.txt", ".github/workflows/release.yml"))
      and "pull_request:" in smoke)
check("installer-smoke also installs into a Hebrew folder with spaces", re.search(r"smoke_install\.ps1 .*-Under .*\"[^\"]*[א-ת][^\"]* [^\"]*\"", smoke) is not None)
# the OCR installer
shas = re.search(r"\$sha = @\{(.*?)\}", ocr, re.S).group(1)
pins = dict(re.findall(r"'(\w+)' = '([0-9A-F]{64})'", shas))
check("install_ocr.ps1: pins for the setup and for each language file, all SHA-256", set(pins) == {"heb", "eng", "setup"}, pins.keys())
urls = re.findall(r"https://[^\s\"']+", ocr)
check("install_ocr.ps1: every address names a fixed version (a tag or a release number), never latest, main or master",
      urls and all(not re.search(r"/(latest|main|master)(/|$)", u) for u in urls) and any("tessdata_fast/4.1.0/" in u for u in urls) and any("/download/5.5.3/" in u for u in urls), urls)
for name, text in (("get_python.ps1", gp), ("install_ocr.ps1", ocr)):
    # a download is a line that starts with Invoke-WebRequest or a call of the retry wrapper (Get-WithRetry)
    dl = len(re.findall(r"^\s*(?:Invoke-WebRequest|Get-WithRetry) ", text, re.M))
    ck = len(re.findall(r"^\s*Assert-Sha \$", text, re.M))
    check(f"{name}: every download is followed by its SHA-256 check ({dl} downloads, {ck} checks)", dl >= 2 and dl == ck, (dl, ck))
    if "function Get-WithRetry" in text:
        body = text[text.index("function Get-WithRetry"):]
        body = re.split(r"\r?\n}", body, maxsplit=1)[0]
        check(f"{name}: the retry wrapper downloads to the file it is given, and gives up after a few tries (throws)",
              body.count("Invoke-WebRequest") == 1 and "-OutFile $out" in body and "throw" in body, body)
    check(f"{name}: a file that is not the expected one is deleted and stops the install", "Remove-Item $path" in text and "throw" in text)
    check(f"{name}: stops at the first error", "$ErrorActionPreference = 'Stop'" in text)

# what the installer and the website say before the program is on the computer (24.12.2026, found by a new user of 2.34)
for name in ("PRIVACY.md", "TERMS.md"):
    t = txt(name)
    he, en = re.search(r"^הבנתי \(Hevanti\), גרסה (\d+\.\d+), [\d.]+\.", t, re.M), re.search(r"^Hevanti \(version (\d+\.\d+), (\d+) (\w{3}) \d{4}\)", t, re.M)
    check(f"{name}: the version is this version, in Hebrew and in English", he and en and he.group(1) == en.group(1) == ver, (he and he.group(), en and en.group()))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_setup_dir as bsd  # noqa: E402


def shown(rtf):
    """The text a reader sees: the \\uN characters back to letters, without the RTF words."""
    rtf = re.sub(r"\\u(-?\d+)\?", lambda m: chr(int(m.group(1)) % 65536), rtf[rtf.index("\n"):].replace("\\\\", "\0"))
    rtf = re.sub(r"\\par\n", "\n", rtf)
    rtf = re.sub(r"\\(?:[a-z]+-?\d* ?)", "", rtf)
    return re.sub("[\u202a\u202c]", "", re.sub(r"(?<!\\)[{}]", "", rtf)).replace("\0", "\\")


pol = bsd.md_rtf(bsd.policy_text())
seen = shown(pol)
check("the installer's policy: plain ASCII RTF with balanced braces", pol.isascii() and len(re.findall(r"(?<!\\){", pol)) == len(re.findall(r"(?<!\\)}", pol)))
check("the installer's policy: no Markdown signs (#, **, `, table lines)", not re.search(r"^\s*#|\*\*|`|\||^-{3}", seen, re.M), re.findall(r".*(?:\*\*|`|\|).*", seen)[:3])
words = lambda s: re.findall(r"[^\W_]+", s)  # noqa: E731
lost = set(words(bsd.policy_text())) - set(words(seen))
check("the installer's policy: every word of PRIVACY.md and TERMS.md is there", not lost, sorted(lost)[:12])
check("the installer's policy: Hebrew from right to left, the English part from left to right",
      re.search(r"\\rtlpar[^\n]*" + re.escape(bsd.rtf_text("בקצרה")), pol) and re.search(r"\\ltrpar[^\n]*In English", pol) and "\\ltrpar" not in pol[:pol.index("In English") - 80])
lic_txt = txt("System", "LICENSE.txt")
lic = shown(bsd.license_rtf(lic_txt))
check("the installer's license: the Hebrew explanation first, then the whole English text", 0 < lic.index("הרישיון בעברית") < lic.index("Permission is hereby granted") < lic.index("רכיבים של צד שלישי"))
lost = set(words(lic_txt)) - set(words(lic)) - {"למעלה"}
check("the installer's license: every word of System/LICENSE.txt is there", not lost, sorted(lost)[:12])
check("the installer shows these two files, and says that the model needs more room than the program",
      "LicenseFile={#Src}\\LICENSE.rtf" in iss and "InfoBeforeFile={#Src}\\PRIVACY.rtf" in iss and re.search(r"^he\.DiskSpaceMBLabel=.*\[mb\].*1\.6GB", iss, re.M))
site = txt("site", "index.html")
check("the website: the size of the download and of the model next to both download buttons", len(re.findall(r"Hevanti-Setup\.exe, <bdi>כ-100MB</bdi>[^<]*<bdi>|Hevanti-Setup\.exe, <bdi>כ-100MB</bdi>.{0,60}1\.6GB", site)) == 2)
check("the website: the names of the Windows buttons in Hebrew and in English, wherever they are explained",
      site.count("הפעל בכל זאת") == site.count("Run anyway") == site.count("More info") == 2, (site.count("הפעל בכל זאת"), site.count("Run anyway")))

# the list of tests in docs/testing.md is made from tests.yml (tools/list_tests.py): a test added to CI without the list fails here
import subprocess  # noqa: E402
_lt = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "list_tests.py")], capture_output=True, text=True, encoding="utf-8")
check("docs/testing.md lists every test that CI runs (python tools/list_tests.py --write)", _lt.returncode == 0, _lt.stderr.strip())

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
