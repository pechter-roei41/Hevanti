"""Where Hevanti photographs the YouTube player (System/Program/live_transcribe.py: screen_rect and friends).
The bug of 14.10.2026: on a computer whose monitors have different scaling, window.screenX is in a mixed scale,
so the picture was taken beside the player - half the player, half Hevanti's own transcript - and every new line
of the transcript looked like a new slide. Any OS:  python3 tools/test_youtube_rect.py"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["BZM_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import live_transcribe as L  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)))
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):   # shown on the run's page (annotations)
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


# A Chrome window maximized on a 2nd monitor at 125% (real pixels 1920..3840 x 0..1032), the page 1536x737 CSS px,
# the player at CSS (40, 120) size 900x506. window.screenX would say 1536 (mixed scale) - wrong by 384 px.
win = (1920, 0, 3840, 1032)
v = {"sx": 1536, "sy": 0, "ow": 1536, "oh": 825.6, "iw": 1536, "ih": 737, "dpr": 1.25, "x": 40, "y": 120, "w": 900, "h": 506}
r = L.screen_rect(v, wins=[(0, 0, 1920, 1040), win])
page_top = 1032 - 737 * 1.25
check("the window of the page is chosen by its shape", r is not None and r["left"] >= 1920, r)
check("left edge on the player", r and abs(r["left"] - (1920 + 40 * 1.25)) <= 1, r)
check("top edge on the player", r and abs(r["top"] - (page_top + 120 * 1.25)) <= 1, r)
check("size in real pixels", r and (r["width"], r["height"]) == (1125, 632), r)
check("inside the window", r and r["left"] + r["width"] <= 3840 and r["top"] + r["height"] <= 1032, r)
check("a tiny player is not photographed", L.screen_rect(dict(v, w=100, h=60), wins=[win]) is None)
if os.name == "nt":
    check("Windows: no page window found -> no picture (no guessing)", L.screen_rect(v, wins=[]) is None)
else:
    check("not Windows: the page's own report is used", L.screen_rect(v, wins=[]) is not None)
check("not the page's shape -> not that window", L.pick_page_window(v, [(0, 0, 800, 1000)]) is None)

# 24.12.2026: scrolled down to the question box, the hidden top of the player is, on the screen, the browser's tabs and bookmarks
check("scrolled: the top of the player is above the page -> no picture", L.screen_rect(dict(v, y=-150), wins=[win]) is None)
check("the page's own bar covers the top of the player -> no picture", L.screen_rect(dict(v, y=30, top=60), wins=[win]) is None)
check("the bottom of the player is under the window -> no picture", L.screen_rect(dict(v, y=400), wins=[win]) is None)
check("just under the page's bar: a picture", L.screen_rect(dict(v, y=60, top=60), wins=[win]) is not None)


class Clock:
    def __init__(self):
        self.pos, self.rect = 0.0, None

    def now(self):
        return self.pos, True, True

    def capture_rect(self):
        return self.rect


def play(clock, seen, start, end):
    """The looks at the video while it plays from start to end, one every 3 seconds."""
    last, out = [None], []
    for clock.pos in range(start, end, 3):
        out.append(L.yt_look(clock, seen, L.Coverage(), lambda pos, within: False, last))
    return out


ck, seen = Clock(), L.Coverage()
play(ck, seen, 0, 30)
check("a part played while the player was not in view is not marked as watched for slides", not seen.covered(5, 20), seen.spans)
ck.rect = {"left": 0, "top": 0, "width": 640, "height": 360}
got = play(ck, seen, 0, 30)
check("...so played again in view it is photographed", all(got) and seen.covered(5, 20) > 0.9, (got, seen.spans))
check("...and a part already watched is not photographed again", not any(play(ck, seen, 5, 20)))


def looks(first, seconds, seen, cover=None, shot=None):
    """The looks at a video that plays for `seconds` from the look at `first`, one every 3 seconds."""
    last, out = [None], []
    ck.pos = first
    while ck.pos < first + seconds:
        out.append(L.yt_look(ck, seen, cover or L.Coverage(), lambda pos, within: shot is not None and abs(shot - pos) <= within, last))
        ck.pos += 3
    return out


# the beginning of a video: there is nothing before second 0, and the first look comes up to 3 seconds after it began
again = {}
for first in (0.0, 0.4, 1.5, 2.9):
    for back in (0.0, 0.4, 1.5, 2.9):
        seen = L.Coverage()
        if not all(looks(first, 30, seen)):
            again[first, back] = "not photographed the first time"
        elif any(looks(back, 20, seen)):
            again[first, back] = "photographed again"
check("back to the very beginning of a video: its first slide is not photographed again", not again, again)
check("...but when the player was not in view at the beginning, it is photographed, also with a picture from a little later in the video",
      looks(0.0, 1, L.Coverage([[12, 30]]), L.Coverage([[0, 30]]), 12) != [None])
seen = L.Coverage()
looks(20.0, 20, seen)
check("a video that was begun in the middle: its beginning is photographed when it is played", all(looks(0.0, 15, seen)), seen.spans)
seen = L.Coverage()
looks(0.0, 1, seen)
check("only a moment of the beginning was seen: it is photographed when it is played again", looks(0.0, 1, seen) != [None], seen.spans)

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
