"""The pinned models and packages (29.11.2026). A model that is not exactly the pinned file is never
loaded and never kept; the version that is fetched is the pinned one; System/requirements.txt has the shape pin_requirements.py writes
and holds every package it asks for. No network, no model (the download steps are made up).   python tools/test_model_pins.py"""
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagekit  # noqa: E402

L = pagekit.boot()
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:300]))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


tmp = tempfile.mkdtemp(prefix="pins_")
L.ERROR_LOG = os.path.join(tmp, "error_log.txt")
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731

# 1. the pins themselves
for repo, (rev, h) in L.MODEL_PINS.items():
    check(f"{repo}: the version is a full commit (40 hex) and the file hash is a SHA-256 (64 hex, lower case)",
          re.fullmatch(r"[0-9a-f]{40}", rev) and re.fullmatch(r"[0-9a-f]{64}", h), (rev, h))
check("the two pins are for two different files", len({v[1] for v in L.MODEL_PINS.values()}) == len(L.MODEL_PINS))
check("the model of each language is a pinned one (no unpinned fall-back is loaded by default)",
      all(L._repo_of(L.model_name(lg)) in L.MODEL_PINS for lg in ("he", "en")) or bool(os.environ.get("LT_MODEL")),
      [(lg, L.model_name(lg), L._repo_of(L.model_name(lg))) for lg in ("he", "en")])

# 2. verify_model: the stamp, the shared folder, a missing file
REPO = "ivrit-ai/whisper-large-v3-turbo-ct2"
real_pin = L.MODEL_PINS[REPO]
GOOD, BAD = b"the pinned model", b"another model!!!"   # (same length: only the hash tells them apart)
assert len(GOOD) == len(BAD)
L.MODEL_PINS[REPO] = (real_pin[0], sha(GOOD))


def folder(content=None, name="f"):
    d = os.path.join(tmp, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    if content is not None:
        with open(os.path.join(d, "model.bin"), "wb") as f:
            f.write(content)
    return d


d = folder(GOOD, "v1")
check("the pinned file passes", L.verify_model(d, REPO) is True)
check("...and leaves a stamp that names the pinned hash", os.path.isfile(os.path.join(d, ".hevanti_ok")) and sha(GOOD) in open(os.path.join(d, ".hevanti_ok")).read())
with open(os.path.join(d, "model.bin"), "wb") as f:
    f.write(BAD)
check("a replaced file fails although a stamp exists", L.verify_model(d, REPO) is False)
d = folder(BAD, "v2")
check("another file of any content fails", L.verify_model(d, REPO) is False)
check("...and gets no stamp", not os.path.exists(os.path.join(d, ".hevanti_ok")))
d = folder(BAD, "v3")
with open(os.path.join(d, ".hevanti_ok"), "w") as f:
    f.write(f"{sha(GOOD)} 1 1")
check("a stamp for a file of another size and time is not believed", L.verify_model(d, REPO) is False)
d = folder(None, "v4")
check("a pinned model with no model.bin fails", L.verify_model(d, REPO) is False)
check("a model that is not pinned passes when its file is there", L.verify_model(folder(BAD, "v5"), "some/unpinned") is True)
# the shared old folder is checked in full every time: a true-looking stamp must not be enough
d = folder(GOOD, "v6")
L.MODEL_DIR_SHARED = False
assert L.verify_model(d, REPO)
st = os.stat(os.path.join(d, "model.bin"))
with open(os.path.join(d, "model.bin"), "r+b") as f:   # changed in place, same size; then its time is put back so the stamp still looks right
    f.write(BAD[:len(GOOD)])
os.utime(os.path.join(d, "model.bin"), ns=(st.st_atime_ns, st.st_mtime_ns))
L.MODEL_DIR_SHARED = True
check("in the shared folder a changed file with a matching stamp is still caught (full check every time)", L.verify_model(d, REPO) is False)
L.MODEL_DIR_SHARED = False

# 3. fast_download: a made-up Hugging Face
L.MODEL_DIR_SHARED = False
L.MODEL_DIR = os.path.join(tmp, "models")
os.makedirs(L.MODEL_DIR)
seen = {}


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def make_http(listing_sha="f" * 40):
    def fake_http(url, headers=None, timeout=30):
        return FakeResp(json.dumps({"sha": listing_sha, "siblings": [
            {"rfilename": "model.bin", "size": len(GOOD)}, {"rfilename": "config.json", "size": 2},
            {"rfilename": "tokenizer.json", "size": 2}, {"rfilename": "preprocessor_config.json", "size": 2}]}).encode())
    return fake_http


def make_big(content):
    def fake_big(repo, rev, fname, dest, size, label, cancel=None):
        seen["big_rev"] = rev
        with open(dest, "wb") as f:
            f.write(content)
    return fake_big


def fake_small(repo, rev, fname, dest):
    seen["small_rev"] = rev
    with open(dest, "wb") as f:
        f.write(b"{}")


keep = (L._http, L._fetch_big, L._fetch_small)
L._http, L._fetch_small = make_http(), fake_small
dest = os.path.join(L.MODEL_DIR, "fast", REPO.replace("/", "__"))

L._fetch_big = make_big(BAD)       # the download arrives as another file (same size)
r = L.fast_download(REPO)
check("a download that is not the pinned file is refused (nothing returned)", r is None, r)
check("...and the file is deleted, with no 'complete' mark", not os.path.exists(os.path.join(dest, "model.bin")) and not os.path.exists(os.path.join(dest, ".complete")))
check("the pinned version is fetched, not the newest one the listing names", seen.get("big_rev") == real_pin[0] and seen.get("small_rev") == real_pin[0], seen)

seen.clear()
L._fetch_big = make_big(GOOD)
r = L.fast_download(REPO)
check("the pinned file is accepted and its folder returned", r == dest and os.path.isfile(os.path.join(dest, ".complete")), r)
check("...with the pinned version recorded in the 'complete' mark", json.load(open(os.path.join(dest, ".complete")))["revision"] == real_pin[0])

# a folder marked complete whose model.bin was replaced later (same size) is never used: the file is deleted and the normal download takes over
with open(os.path.join(dest, "model.bin"), "wb") as f:
    f.write(BAD)
# (a file replaced later has a later time: Windows' clock moves in steps of up to ~16 ms, so a file written right after the check
# could keep the very same time and size, which is what .hevanti_ok remembers. Seen 10.12.2026: the test failed on a fast run.)
_st = os.stat(os.path.join(dest, "model.bin"))
os.utime(os.path.join(dest, "model.bin"), ns=(_st.st_atime_ns, _st.st_mtime_ns + 2_000_000_000))
r = L.fast_download(REPO)
check("a 'complete' folder whose file was replaced is not used", r is None, r)
check("...the replaced file is deleted and the 'complete' mark is gone", not os.path.exists(os.path.join(dest, "model.bin")) and not os.path.exists(os.path.join(dest, ".complete")))
r = L.fast_download(REPO)
check("the next try downloads the pinned file again", r == dest and sha(open(os.path.join(dest, "model.bin"), "rb").read()) == sha(GOOD), r)

# 4. model_on_disk (the fast folder; the library of faster-whisper is not needed)
L._http, L._fetch_big, L._fetch_small = keep
check("model_on_disk: the pinned file in a complete fast folder counts", L.model_on_disk("he") is True)
with open(os.path.join(dest, "model.bin"), "wb") as f:
    f.write(BAD[:-1] + b"x")
check("model_on_disk: a replaced file does not count", L.model_on_disk("he") is False)
os.remove(os.path.join(dest, "model.bin"))
check("model_on_disk: a missing file does not count", L.model_on_disk("he") is False)

L.MODEL_PINS[REPO] = real_pin
shutil.rmtree(tmp, ignore_errors=True)

# 5. System/requirements.txt against pin_requirements.py
import pin_requirements as P  # noqa: E402
txt = open(P.OUT, encoding="utf-8").read()
check("requirements.txt starts with the header pin_requirements.py writes", txt.startswith(P.HEADER), txt[:120])
entries = re.findall(r"^([A-Za-z0-9_.\-]+)==([0-9][^\s\\]*) \\\n    --hash=sha256:([0-9a-f]{64})$", txt, re.M)
body = [ln for ln in txt.splitlines() if ln.strip() and not ln.startswith("#")]
check("every line is either 'name==version \\' or its one hash (nothing else slips in)", len(body) == 2 * len(entries) and len(entries) >= 20, (len(body), len(entries)))
names = [e[0].lower() for e in entries]
check("no package is listed twice", len(names) == len(set(names)), sorted({n for n in names if names.count(n) > 1}))
check("names are written the way pin_requirements.py writes them (lower case, '-')", all(n == n.replace("_", "-").lower() for n in (e[0] for e in entries)))
for w in P.WANTED:
    n = re.split(r"[<>=!~ ]", w)[0].replace("_", "-").lower()
    check(f"requirements.txt holds {n} (asked for in pin_requirements.py)", n in names)
check("the file ends with a newline and uses no Windows line ends (pip reads it the same everywhere)", txt.endswith("\n") and "\r" not in txt)

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
