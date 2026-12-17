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

`.github/workflows/tests.yml` runs every test below on each push and pull request; the list is made from its step names (`python tools/list_tests.py --write` after adding or renaming a test step; `test_release_files` fails CI while the list is behind). The browser tests (Windows only in CI) need Playwright and Edge; elsewhere set `HEVANTI_TEST_CHROMIUM=<path to a Chromium>` and install the `playwright` Python package. With no Playwright or no browser they print SKIP and exit 0, except in CI on Windows, where that is a failure (`tools/_browser.py`). `test_av` needs `av` and `faster-whisper`.

<!-- tests:start (made by tools/list_tests.py --write) -->

52 tests in CI:

| test | what it checks | runs on |
|---|---|---|
| `test_core` | The core - the marks, the settings the floating window relies on | Windows, Linux |
| `test_core_ui` | The core in a browser - the marks tab, the consent, the ask box, the floating window | Windows |
| `test_design3` | Design round 3 - one green on the home page, the selected shapes, the lecture menu, the split settings (browser) | Windows |
| `test_modals` | Every dialog works with the keyboard - the focus goes in, Tab stays inside, Escape cancels, the focus comes back (browser) | Windows |
| `test_narrow` | Nothing scrolls sideways at 320 px, and the focus ring of the floating window (browser) | Windows |
| `test_mini_send` | The floating window's ask box - the round arrow inside the box, one to four lines, Enter and Shift+Enter, the follow-ups at the end of the answer (browser) | Windows |
| `test_mini_sound` | The floating window says when the speakers are muted (browser) | Windows |
| `test_live_panel` | The live lecture screen - the transcript full width by default, one button opens and closes the question and the screenshot, remembered (browser) | Windows |
| `test_mini_idle` | The floating window with no lecture - the note, the star off, the start button and the last lecture at the bottom (browser) | Windows |
| `test_motion` | The quiet motion - the sliding tabs, a mark drawn like a highlighter, the check of the saved card; all off with motion off (browser) | Windows |
| `test_review_222` | The review of 2.22 - the saved course at home whichever answer is late, the top bar, the settings, the star (browser) | Windows |
| `test_home_modes` | The home page by state - first time, a lecture running, a lecture just saved, a regular day; one green each (browser) | Windows |
| `test_readiness` | The readiness fixes - no cards on an empty lecture, no doubled title, the key box, Enter cancels a link offer, no microphone icon (browser) | Windows |
| `test_ai_flow` | The question to Gemini, from the sound to the answer - a model that fails, the quota, what is kept (made-up Gemini) | Windows, Linux |
| `test_cli` | Answers through the student's own subscription - Claude Code, Codex, Antigravity (a made-up CLI for each) | Windows, Linux |
| `test_ai_flow_ui` | The page offers the student's own AI apps when the quota is used up (browser, made-up Gemini) | Windows |
| `test_token` | The secret of a run - the pages and what they show only for a browser that came with it | Windows, Linux |
| `test_settings` | Saving the settings and the key - whole or not at all, a damaged file, two threads at once, no key without encryption | Windows, Linux |
| `test_gemini` | The connection to Gemini - every error Google gives, a stream that stops, is cut or is slow, at most two models for a live question | Windows, Linux |
| `test_offline_lecture` | No internet or a network that interferes mid-lecture - what the student is told, and a formula slide read once the connection is back | Windows, Linux |
| `test_contrast` | Colours - the pages use the tokens of DESIGN.md, and every colour pair keeps its contrast (computed) | Windows, Linux |
| `test_mcp` | The AI connector | Windows, Linux |
| `test_course_ai` | The AI of each course | Windows, Linux |
| `test_review_p1` | Findings of the review of 16.11.2026 (P0/P1) - known bugs are listed, a fixed one must lose its mark | Windows, Linux |
| `test_review_p2` | Findings of the review of 16.11.2026 (P2) - the backup folder, settings log, report cleaner, uninstall, course names, glossary, player, tabs, headings, wording (the browser part runs where Edge or Chrome exists) | Windows, Linux |
| `test_review_1122` | Findings of the review of 22.11.2026 (P1) - the landing page menu stays hidden, the profile-kill helper spares a window opened during its pause | Windows, Linux |
| `test_button_freeze` | The floating button logs its errors and recovers from a stuck turn (the guards are in place) | Windows, Linux |
| `test_long_rename` | A rename that fails on a path over 260 characters keeps the lecture (Windows) | Windows, Linux |
| `test_monitor` | Which screen is photographed when there are two or more | Windows, Linux |
| `test_hardening` | Small hardening fixes - a context too long, a request too big, model order, a network in the way, a monotonic clock | Windows, Linux |
| `test_privacy_gate` | The privacy gate - 127.0.0.1 only, the secret of the run, another site or Host refused | Windows, Linux |
| `test_model_pins` | The pinned models and packages - a model that is not the pinned file is never used, requirements.txt matches pin_requirements.py | Windows, Linux |
| `test_gemini_limits` | The waiting times and limits of a question to Gemini - the real numbers and the sums, the models tried, the light model, the quota | Windows, Linux |
| `test_release_files` | The files of a release - one version number everywhere, the downloads pinned by SHA-256 the same way in every place | Windows, Linux |
| `test_marks` | The marks (star) - what the mark does for a live lecture, a video and a recording, the shortcut's action, and that a mark opens 8 seconds before | Windows, Linux |
| `test_hotkeys` | The global shortcuts - each key's action on its own thread, the pause and the mark, the keys in the guide; on Windows the real registration and release | Windows, Linux |
| `test_uninstall` | Removing Hevanti - "no" deletes nothing, the key always goes, the lectures only after their own "yes", the shared models folder keeps others' files | Windows, Linux |
| `test_update` | The update check - newer, same and older versions, a broken answer, turned off sends nothing, only the project's GitHub page is opened | Windows, Linux |
| `test_ai_config` | The AI apps' settings and the cloud copy - only our entry changes, one backup, a broken file is not touched, the cloud copy is text only | Windows, Linux |
| `test_quota` | The free quota and the paid-plan question | Windows, Linux |
| `test_youtube_rect` | Photographing the YouTube player | Windows, Linux |
| `test_stop` | Stopping a lecture right after starting it | Windows, Linux |
| `test_model_download` | Model download progress, restart, quit and the stop budget | Windows, Linux |
| `test_zip_download` | Quick draft model download | Windows, Linux |
| `test_icons` | Icons are not leaked | Windows, Linux |
| `test_panopto` | Recordings from Panopto | Windows, Linux |
| `test_live_loop` | The live lecture loop - what is cut, written and kept; the device that disconnects; falling behind; the GPU (no model, no sound card) | Windows, Linux |
| `test_av` | Reading a recording with a new PyAV | Windows, Linux |
| `test_recording` | A recorded lecture - blocks, the watched part first, silence, the player's state and page (no model) | Windows, Linux |
| `test_course_guess` | Which course is the lecture about to start - from a window's title or the weekly schedule | Windows, Linux |
| `test_slides` | Slides and questions - only stable slides, a picture when a question begins, "what I missed" (3, 7, 15 minutes) | Windows, Linux |
| `test_smooth_capture` | Smooth screen capture - Desktop Duplication, and mss when it cannot (a video does not jump at every look) | Windows, Linux |

<!-- tests:end -->

`tools/scan_secrets.py` looks for a real key in the tracked files (CI). The packages of the installer are pinned with SHA-256 in `System/requirements.txt` (update it with `tools/pin_requirements.py`, then test); the downloads in `get_python.ps1`, `install_ocr.ps1` and `release.yml` are checked by SHA-256 too, and the release runs every test before it builds.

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
