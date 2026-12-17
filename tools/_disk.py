"""Free disk space for the tests, so they do not depend on the real disk.

Hevanti refuses a backup, an upload or a download when fewer than DISK_SPARE (500 MB) would be left. A test that
needs one of those to work wraps it in `free_space(ROOMY)`; a test of the refusal wraps it in `free_space(FULL)`.

HEVANTI_TEST_DISK_FREE_MB=<n> makes every disk look like it has n MB free for the whole run (outside free_space),
to check that the tests themselves pass on a nearly full disk:
  HEVANTI_TEST_DISK_FREE_MB=50 python tools/test_core.py"""
import collections
import contextlib
import os
import shutil

Usage = collections.namedtuple("usage", "total used free")
ROOMY = 100 << 30   # 100 GB free
FULL = 50 << 20     # 50 MB free: below DISK_SPARE
_real = shutil.disk_usage


def _fake(free):
    return lambda path: Usage(max(free, 1 << 30) * 2, max(free, 1 << 30) * 2 - free, free)


@contextlib.contextmanager
def free_space(free):
    """Every disk has `free` bytes free inside the block (shutil.disk_usage, which Hevanti reads at call time)."""
    before = shutil.disk_usage
    shutil.disk_usage = _fake(free)
    try:
        yield
    finally:
        shutil.disk_usage = before


def simulate_from_env():
    mb = os.environ.get("HEVANTI_TEST_DISK_FREE_MB")
    if mb:
        shutil.disk_usage = _fake(int(mb) << 20)
        print(f"(simulated disk: {mb} MB free)", flush=True)


simulate_from_env()
