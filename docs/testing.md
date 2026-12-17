# Hevanti testing

<!-- Moved out of CLAUDE.md on 17.12.2026 to keep its always-loaded context small. Keep it up to date like CLAUDE.md. -->

## Testing

Plain Python scripts, no pytest. Each prints `all passed` or the failures and exits non-zero. Set `PYTHONUTF8=1` (Hebrew, Windows).

```
python -m pip install numpy pillow
python tools/test_core.py
python tools/test_mcp.py
python tools/test_course_ai.py
```

`.github/workflows/tests.yml` runs these on Windows and Linux: `test_core`, `test_contrast` (colours and contrast, computed from DESIGN.md), `test_settings` (saving settings and the key, deleting every copy of it), `test_gemini` (every error Google gives, a stream that stops or is cut, the limits), `test_ai_flow` (the question to Gemini from the sound to the answer, with a made-up Gemini), `test_cli` (answers through the student's own Claude Code / Codex / Antigravity, with a made-up CLI), `test_mcp`, `test_course_ai`, `test_quota`, `test_youtube_rect`, `test_stop`, `test_model_download` (model download progress, restart, quit and the stop budget; no network), `test_panopto`, `test_live_loop`, `test_hotkeys` (the shortcuts; on Windows they are really registered and released), `test_uninstall` (removal, run on made-up folders, pip never called), `test_update` (the update check against a made-up GitHub), `test_ai_config` (the AI apps' settings files and the cloud copy), `test_recording`, `test_course_guess`, `test_slides`, plus `test_av` (needs `av` and `faster-whisper`). `test_core` also covers the quick-start decision and its commands, the floating button and the report; `test_core_ui.py`, `test_design3.py` (the decisions of design round 3 stay: one solid green at home, two selected shapes, the lecture menu, the split settings tabs, the report dialog holds the tool's messages), `test_narrow.py` (320 px: no sideways scroll on any screen, light and dark; the focus ring of the floating window) and `test_mini_send.py` (the floating window's round send arrow, the box growing to four lines, Enter and Shift+Enter, the follow-ups at the end of the last answer), `test_live_panel.py` (the live lecture screen: the transcript full width by default, one button opens and closes the side panel, remembered in `live_panel`) and `test_mini_sound.py` (the floating window and the live screen say when the speakers are muted or the sound is very quiet), `test_ai_flow_ui.py` (the page offers ChatGPT/Gemini/Claude when the quota is used up) need Playwright and Edge, so they run on Windows only; elsewhere set `HEVANTI_TEST_CHROMIUM=<path to a Chromium>` and install the `playwright` Python package. With no Playwright or no browser they print SKIP and exit 0, except in CI on Windows, where that is a failure (`tools/_browser.py`).

`test_modals.py` (every dialog works with the keyboard), `test_home_modes.py` (the states of the home page: which one shows, the same home with a lecture running or saved plus only "למסך ההרצאה", one green and one shadow each, 320 px) and `test_review_222.py` (the saved course at home when `/api/app` or `/api/library` answers late, the top bar at 390 px, settings details) run with the browser tests. In CI every test step runs through `tools/ci_step.py`: a time limit of its own (300 s; `--timeout` for a longer one), after which the test and everything it started are ended; a row per test (passed / failed / timed out, seconds) on the run's summary page; and `if: ${{ !cancelled() }}`, so one failing test does not hide the tests after it. A new test step in `tests.yml` follows the same pattern. On Windows the tests run in three jobs side by side (`matrix.shard`: `browser-a`, `browser-b`, `rest`, about 5-6 minutes each; Linux runs `rest`): a new browser test goes in the lighter browser half (`&& matrix.shard == 'browser-…'`), any other test in `rest`. `tools/scan_secrets.py` looks for a real key in the tracked files (CI). The packages of the installer are pinned with SHA-256 in `System/requirements.txt` (update it with `tools/pin_requirements.py`, then test); the downloads in `get_python.ps1`, `install_ocr.ps1` and `release.yml` are checked by SHA-256 too, and the release runs every test before it builds.

`tools/review_design.py` is a measurement review (overflow at narrow widths and at larger text, click targets under 24 px, controls with no name, focus rings, text contrast from the real colours; made-up data, changes nothing): run it before a design round.

Not in CI, run by hand on Windows: `test_mini_place.py` (opens a real window, needs Edge or Chrome), `test_quick_draft.py` (needs the Whisper model and a 60 s Hebrew clip), `bench_transcribe.py` (is transcription fast enough for live on this computer: below 1 means yes), `smoke_server.py` and `smoke_install.ps1` (an installed copy).

Real runs on Windows (learnt on 18-19.11.2026; the scripts are throwaway, not in the repo): a test copy is `live_transcribe.py --app` with its own `BZM_DATA_DIR` and `LOCALAPPDATA`, **always with the models junction** (a copy without it downloads the transcription model again, about 1.6 GB each time), the models are never removed (`rmdir` on the junction only), and the test copy's Edge windows, which are started with its own folder in their command line or whose parent has gone, are closed at the end. The speakers can carry a lecture by the Windows English voice (`System.Speech`, no download) or by Dvir Ross's video in a separate Edge. Look at windows with `PrintWindow` from a DPI-aware process (otherwise the picture is cut at 125%) and press things with a real mouse only after `WindowFromPoint` says the point is on the test copy's own window. Edge draws its own title bar inside the client area of an app window (about 30 DIP): the page starts below it. The embeddable Python ignores the current folder for `-c`: add the program folder to `sys.path`.

Tests cover logic, not a real lecture. On Roei's computer the computer-control screenshot tool minimizes windows that are not allowed, including a test copy's round button: look at a test copy's windows with `PrintWindow` instead, and never touch his own windows or library (a test copy gets its own `BZM_DATA_DIR` and `LOCALAPPDATA`; the models can be reached with a directory junction, removed with `rmdir`, never with `rm -rf`). A lecture to test with: Dvir Ross, YouTube `F1_uOZeYLVE` (CC BY, Hebrew, 43 min). Before a release, run `docs/real-lecture-test.md` on a real Windows computer. Run the relevant `tools/test_*.py` after every change and add a test for each bug fixed. If you touch the screenshots, the live loop, the marks or the floating window, say what you could and could not check without Windows.

## Running the app to check the UI (works on Linux)

The server and every page run on Linux; only the Windows-specific parts (hotkeys, the floating button, DPAPI, window capture, audio capture) do not. Verified on 10.11.2026 with a seeded library:

```
mkdir -p /tmp/h/data/"הקורסים שלי"/"קורס בדיקה"/"הרצאה 1" /tmp/h/local
# put a "<lecture>.txt" with lines like "[09:01:00 | +0:01:00] text" in the lecture folder
PYTHONUTF8=1 BZM_NO_BROWSER=1 BZM_DATA_DIR=/tmp/h/data LOCALAPPDATA=/tmp/h/local python3 System/Program/live_transcribe.py --app &
```

Then open `http://127.0.0.1:8765/` (and `/mini` for the floating window) with Playwright (`require('playwright')`, Chromium, no install needed in the cloud container). Notes:
- With no key the home page is its "בואו נתחיל" state (no modal any more; the key can be skipped by saving a fake key, `math={"key": L.keep_secret("AQ.fake"), "ask": True}`, in the test library's settings, or `has_key` in a faked `/api/app`; a page opened by hand (`BZM_NO_BROWSER=1`) gets no "a key is a must" dialog, `key_nag` in a faked `/api/app` shows it).
- Top tabs are `[data-nav="home|courses|how|settings"]`; settings tabs are `#setTabs > *`; the course page opens from the "דף הקורס" button on the home page.
- Without a Gemini key the home page is "בואו נתחיל" and the top bar says "חסר מפתח". No network or model is needed to render any page.
- The console output looks reversed on Linux (Hebrew without bidi), which is harmless.
- Stop it with `pkill -f "live_transcribe.py --app"`. A real lecture, the transcript, the answers and the Windows features cannot be checked this way.
