"""Colours: (1) the CSS variables of the pages are the tokens of DESIGN.md, and (2) every colour pair the design depends on keeps its
contrast - 4.5:1 for text, 3:1 for a graphic part - in the light and the dark theme, computed from DESIGN.md (tools/contrast.py).
No browser, any OS:
  python3 tools/test_contrast.py"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contrast as C  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:400]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


D = C.design_colors()
APP_LIGHT, APP_DARK = C.css_vars("app.html")


def col(x):
    """A colour: a token of DESIGN.md, a '#RRGGBB', or a CSS variable of app.html as 'css:--name' (light) / 'cssdark:--name' (dark)."""
    if x.startswith("#"):
        return x.upper()
    if x.startswith("css:"):
        return APP_LIGHT[x[4:]]
    if x.startswith("cssdark:"):
        return APP_DARK[x[8:]]
    return D[x]


# ---------------------------------------------------------------------------------------- 1. the pages use the tokens of DESIGN.md
for page in ("app.html", "mini.html", "player.html", "quick.html"):
    light, dark = C.css_vars(page)
    bad = []
    for var, (lt, dt) in C.VAR_TO_TOKEN.items():
        if var in light and lt and light[var] != D[lt]:
            bad.append((page, var, light[var], D[lt]))
        if var in dark and dt and dark[var] != D[dt]:
            bad.append((page, var, dark[var], D[dt]))
    check(f"{page}: its CSS colours are the tokens of DESIGN.md (light and dark)", not bad, bad)

# ---------------------------------------------------------------------------------------- 2. the pairs the design depends on
TEXT, GRAPHIC = 4.5, 3.0
PAIRS = [
    # (what, light foreground, light background, dark foreground, dark background, minimum)
    ("player: the notice's second line (muted) on its green bar (accent-soft)", "css:--muted", "css:--accent-soft", "cssdark:--muted", "cssdark:--accent-soft", TEXT),
    ("home: the first-time settings tip (ink) on its green bar (accent-soft)", "css:--fg", "css:--accent-soft", "cssdark:--fg", "cssdark:--accent-soft", TEXT),
    ("player: the notice's title (ink) on its green bar (accent-soft)", "css:--fg", "css:--accent-soft", "cssdark:--fg", "cssdark:--accent-soft", TEXT),
    ("placeholder (ink-muted) on a field of paper", "ink-muted", "paper", "night-muted", "night-paper", TEXT),
    ("placeholder (ink-muted) on a sheet", "ink-muted", "sheet", "night-muted", "night-sheet", TEXT),
    ("placeholder (ink-muted) on sunk paper", "ink-muted", "sunk-paper", "night-muted", "night-sunk", TEXT),
    ("ghost button (green text) on the caution bar", "board-green", "css:--warn-bg", "night-green", "cssdark:--warn-bg", TEXT),
    ("transcript timestamp (ink-muted, mono) on the highlighted line (the one opened from a mark or a search)", "ink-muted", "css:--now", "night-muted", "cssdark:--now", TEXT),
    ("the tick of a checked box (white by day, black at night, as the browser picks it) on the board green", "#FFFFFF", "board-green", "#000000", "night-green", GRAPHIC),
    ("logo: the ה (white, the same in the dark theme) on the bubble (board green, the same in the dark theme)", "#FFFFFF", "board-green", "#FFFFFF", "board-green", TEXT),
    ("logo: the detached left leg of the ה (green soft) on the bubble, the same in both themes", "board-green-soft", "board-green", "board-green-soft", "board-green", GRAPHIC),
    ("logo: the bubble against the paper of the top bar (by day; the dark theme keeps the same mark, 2.77:1 on night paper: known)", "board-green", "paper", "board-green", "paper", GRAPHIC),
    ("a checked box (board green) against the paper it sits on", "board-green", "paper", "night-green", "night-paper", GRAPHIC),
    ("a search match (ink) on the soft green, on paper and on a sheet: the text on the highlighted word", "ink", "board-green-soft", "night-ink", "night-green-soft", TEXT),
    ("a search match: the green underline against the paper it sits on", "board-green", "paper", "night-green", "night-paper", GRAPHIC),
    ("the question bubble (ink) on the soft green", "ink", "board-green-soft", "night-ink", "night-green-soft", TEXT),
    ("the focus ring in high-contrast mode (ink) against the paper", "ink", "paper", "night-ink", "night-paper", GRAPHIC),
    ("text (ink) on the highlighter band of a marked transcript line (mark-line)", "ink", "mark-line", "night-ink", "night-mark-line", TEXT),
    ("the ★ mark (ink, a graphic part) on the mark-line", "ink", "mark-line", "night-ink", "night-mark-line", GRAPHIC),
    ("a time that can be opened (green link) on paper, where answers are", "board-green", "paper", "night-green", "night-paper", TEXT),
    ("a time that can be opened (green link), hovered, on the soft green", "board-green", "board-green-soft", "night-green", "night-green-soft", TEXT),
    ("the text of the solid green button (white by day, near black at night) on the green", "#FFFFFF", "board-green", "#0E1A14", "night-green", TEXT),
    ("the delete-course button (recording red, danger outline) on a sheet", "recording-red", "sheet", "night-recording", "night-sheet", TEXT),
    ("hovered delete button and the blur-box close X: the ink of --accent-ink (white by day, near black at night) on recording red", "#FFFFFF", "recording-red", "#0E1A14", "night-recording", TEXT),
    ("large captions window: the draft line (night-muted) on black", "night-muted", "#000000", "night-muted", "#000000", TEXT),
    ("large captions window: the button (night-green) on black", "night-green", "#000000", "night-green", "#000000", TEXT),
    ("the outline buttons at home (green text), hovered or focused, on the soft green fill", "board-green", "board-green-soft", "night-green", "night-green-soft", TEXT),
    ("NVIDIA strip at home: the title (ink) on the soft green", "ink", "board-green-soft", "night-ink", "night-green-soft", TEXT),
    ("NVIDIA strip at home: the explanation (muted ink) on the soft green", "ink-muted", "board-green-soft", "night-muted", "night-green-soft", TEXT),
    ("NVIDIA strip at home: the ghost button (green text) on the soft green", "board-green", "board-green-soft", "night-green", "night-green-soft", TEXT),
    ("NVIDIA strip at home: the bolt (green) on its round sheet", "board-green", "sheet", "night-green", "night-sheet", GRAPHIC),
    ("NVIDIA strip at home: the close X (muted ink) on the soft green", "ink-muted", "board-green-soft", "night-muted", "night-green-soft", GRAPHIC),
    ("the focus ring of the outline buttons at home (green, 3 px) against the paper", "board-green", "paper", "night-green", "night-paper", GRAPHIC),
    ("a ghost button (green text) on sunk paper: the course offer in the small window and in the live view", "board-green", "sunk-paper", "night-green", "night-sunk", TEXT),
    ("home, first run: the filled part of the model download bar (green) on its track (sunk paper)", "board-green", "sunk-paper", "night-green", "night-sunk", GRAPHIC),
    ("home, first run: the filled part of the model download bar (green) against the card (sheet)", "board-green", "sheet", "night-green", "night-sheet", GRAPHIC),
    ("text (ink) on sunk paper: the course offer", "ink", "sunk-paper", "night-ink", "night-sunk", TEXT),
    ("caution text on the caution bar", "css:--warn-fg", "css:--warn-bg", "cssdark:--warn-fg", "cssdark:--warn-bg", TEXT),
    # the home page by state (17.11.2026)
    # the time-axis look (24.12.2026): the app
    ("time axis: text (ink) on the ground", "axis-ink", "axis-ground", "night-axis-ink", "night-axis-ground", TEXT),
    ("time axis: muted text on the ground", "axis-muted", "axis-ground", "night-axis-muted", "night-axis-ground", TEXT),
    ("time axis: muted text on a slot of the week (sunk)", "axis-muted", "axis-sunk", "night-axis-muted", "night-axis-sunk", TEXT),
    ("time axis: muted text on a hovered slot or row, or a line opened in the transcript (green soft)", "axis-muted", "board-green-soft", "night-axis-muted", "night-green-soft", TEXT),
    ("time axis: 'פתיחה' (green text) on a slot of the week", "board-green", "axis-sunk", "night-green", "night-axis-sunk", TEXT),
    ("time axis: a ghost button and a link (green text) on the ground", "board-green", "axis-ground", "night-green", "night-axis-ground", TEXT),
    ("time axis: the tabs (ink) on the top band", "axis-ink", "axis-head", "night-axis-ink", "night-axis-head", TEXT),
    ("time axis: text (ink) on a marked line", "axis-ink", "mark-line", "night-axis-ink", "night-mark-line", TEXT),
    ("time axis: the edge of a field or a choice group against the ground", "axis-edge", "axis-ground", "night-axis-edge", "night-axis-ground", GRAPHIC),
    ("time axis: the line of a slide on the axis", "axis-tick", "axis-track", "night-axis-tick", "night-axis-track", GRAPHIC),
    ("time axis: the outline of a ★ on the axis", "css:--warn-fg", "axis-track", "cssdark:--warn-fg", "night-axis-track", GRAPHIC),
    ("time axis: the bubble of a question against the ground", "board-green", "axis-ground", "night-green", "night-axis-ground", GRAPHIC),
    ("time axis: the edge of a field in a dialog against its sheet", "axis-edge", "axis-surface", "night-axis-edge", "night-axis-surface", GRAPHIC),
    ("time axis: 'מקליט' and the delete button (recording red) on the ground", "recording-red", "axis-ground", "night-recording", "night-axis-ground", TEXT),
    ("time axis: the watched part of a YouTube video (green) on its track", "board-green", "axis-track", "night-green", "night-axis-track", GRAPHIC),
    ("time axis: the waiting lines of an answer on the ground", "board-green-line", "axis-ground", "night-green-line", "night-axis-ground", GRAPHIC),
    # the small windows (24.12.2026)
    ("player: the place now (ink) on the transcribed part of its axis", "axis-ink", "axis-track", "night-axis-ink", "night-axis-track", GRAPHIC),
    ("player: the place now (ink) on the part not yet transcribed", "axis-ink", "axis-sunk", "night-axis-ink", "night-axis-sunk", GRAPHIC),
    ("player: a slide on the part not yet transcribed", "axis-tick", "axis-sunk", "night-axis-tick", "night-axis-sunk", GRAPHIC),
    ("player: the outline of a ★ on the part not yet transcribed", "css:--warn-fg", "axis-sunk", "cssdark:--warn-fg", "night-axis-sunk", GRAPHIC),
    ("player: the green ring of a marked line that plays now", "board-green", "mark-line", "night-green", "night-mark-line", GRAPHIC),
    ("floating window: a failed answer (recording red) on the cream", "recording-red", "axis-ground", "night-recording", "night-axis-ground", TEXT),
    ("home: the ★ drawn in yellow keeps its caution-ink outline against the sheet (the yellow alone is too light)", "css:--warn-fg", "sheet", "cssdark:--warn-fg", "night-sheet", GRAPHIC),
    ("home: the ★ outline (caution-ink) on the mark-line of a mark row", "css:--warn-fg", "mark-line", "cssdark:--warn-fg", "night-mark-line", GRAPHIC),
    ("home: the time and the words of a mark (ink) on the mark-line", "ink", "mark-line", "night-ink", "night-mark-line", TEXT),
    ("home: the red 'מקליט' label (recording red) on its pill: a sheet with a red edge (on sunk paper it was 4.16:1 by day)", "recording-red", "sheet", "night-recording", "night-sheet", TEXT),
    ("home: the red dot and edge of the 'מקליט' pill against the sheet", "recording-red", "sheet", "night-recording", "night-sheet", GRAPHIC),
    ("home: the line said now (now-ink) (green soft), in the 'מה נאמר עכשיו' box", "css:--now-ink", "css:--now", "cssdark:--now-ink", "cssdark:--now", TEXT),
    ("home: the earlier lines (ink) and the box title (ink-muted) on sunk paper", "ink-muted", "sunk-paper", "night-muted", "night-sunk", TEXT),
    ("home: 'עצירת התמלול' (recording red text, ghost) on a sheet", "recording-red", "sheet", "night-recording", "night-sheet", TEXT),
    # the floating button (9.12.2026): its red dot (the same C2412D in both themes) sits in a ring of the page's colour (red on the green is only 1.21:1)
    ("floating button: the red dot against its ring of paper (by day) and of night paper (at night)", "recording-red", "paper", "recording-red", "night-paper", GRAPHIC),
    # a recording watched in the player (10.12.2026): a white disc with a Board Green play triangle in a black ring, the same in both themes
    ("floating button: the green play triangle on its white disc", "board-green", "#FFFFFF", "board-green", "#FFFFFF", GRAPHIC),
    ("floating button: the white play disc against its black ring", "#FFFFFF", "#1C1B16", "#FFFFFF", "#1C1B16", GRAPHIC),
]
for what, lf, lb, df, db, need in PAIRS:
    r_light, r_dark = C.ratio(col(lf), col(lb)), C.ratio(col(df), col(db))
    print(f"   {what}: light {r_light:.2f}:1, dark {r_dark:.2f}:1 (needs {need}:1)")
    check(f"contrast, light: {what}", r_light >= need, f"{r_light:.2f}")
    check(f"contrast, dark: {what}", r_dark >= need, f"{r_dark:.2f}")

# ---- the waiting lines of an answer (ask.js): Board Green Line, a graphic part held to 3:1 on the card they sit on (paper, or a sheet) in both themes.
# The light that crosses them is Board Green Soft by day and Night Green Shine at night (lighter than the line, so it reads as a shine).
_ask = open(os.path.join(C.PROG, "ask.js"), encoding="utf-8").read().upper()
check("ask.js: the waiting lines use the tokens of DESIGN.md (line and shine, light and night)",
      all(D[t] in _ask for t in ("board-green-line", "board-green-soft", "night-green-line", "night-green-shine")))
for what, a, bg, need in (("by day on paper", "board-green-line", "paper", GRAPHIC), ("by day on a sheet", "board-green-line", "sheet", GRAPHIC),
                          ("at night on night paper", "night-green-line", "night-paper", GRAPHIC), ("at night on a night sheet", "night-green-line", "night-sheet", GRAPHIC)):
    r = C.ratio(D[a], D[bg])
    print(f"   waiting lines {what}: {r:.2f}:1")
    check(f"waiting lines {what} keep 3:1 against the card", r >= need, f"{r:.2f}")
check("the shine is lighter than the line, by day and by night", C.luminance(D["board-green-soft"]) > C.luminance(D["board-green-line"]) and C.luminance(D["night-green-shine"]) > C.luminance(D["night-green-line"]))

# ---- one colour, one meaning: the mark-line is not the now-line (the line being played, or opened at a moment) ----
check("mark-line is a colour of its own: not the now-line, in DESIGN.md and in the page (light and dark)",
      D["mark-line"] != D["board-green-soft"] and APP_LIGHT["--mark-line"] != APP_LIGHT["--now"] and APP_DARK["--mark-line"] != APP_DARK["--now"],
      (D["mark-line"], D["board-green-soft"]))
bands = [("light", C.ratio(D["mark-line"], D["paper"]), C.ratio(D["mark-line"], D["board-green-soft"])), ("dark", C.ratio(D["night-mark-line"], D["night-paper"]), C.ratio(D["night-mark-line"], APP_DARK["--now"]))]
for theme, vs_paper, vs_now in bands:
    print(f"   mark-line, {theme}: {vs_paper:.2f}:1 against the paper, {vs_now:.2f}:1 against the now-line")

# ---- the green start card text is the plain ink-on-green colour (it was a 88% mix: 3.36:1 by day), and the slider is green like the boxes ----
_app = open(os.path.join(C.PROG, "app.html"), encoding="utf-8").read()
check("the delete-course button is the danger outline (red text on the sheet), not red on a sunk fill", 'id="cDelete" type="button">' in _app and 'class="btn danger small" id="cDelete"' in _app)
check("the hovered delete button and the blur-box X use var(--accent-ink) on recording red, not a fixed white",
      ".btn.danger:hover{background:var(--rec);color:var(--accent-ink)}" in _app and "background:var(--rec);color:var(--accent-ink);cursor:pointer" in _app)
check("no yellow outside the star mark: the large-captions window does not use #ffd84d", "ffd84d" not in _app.lower())
check("the opacity slider gets the same accent-colour as the check boxes (no system blue)", "input[type=range]{accent-color:var(--accent)}" in _app)

print()
print("all passed" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
