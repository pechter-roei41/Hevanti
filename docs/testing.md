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

67 tests in CI:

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
| `test_time_axis` | The time axis - the week at home, the axis with the mouse and the keyboard, the ledger, one look on every screen (browser) | Windows |
| `test_youtube_page` | The YouTube screen - another video after a blocked one, no slides while the player is not in view (browser, made-up YouTube) | Windows |
| `test_readiness` | The readiness fixes - no cards on an empty lecture, no doubled title, the key box, Enter cancels a link offer, no microphone icon (browser) | Windows |
| `test_ai_flow` | The question to Gemini, from the sound to the answer - a model that fails, the quota, what is kept (made-up Gemini) | Windows, Linux |
| `test_cli` | Answers through the student's own subscription - Claude Code, Codex, Antigravity (a made-up CLI for each) | Windows, Linux |
| `test_ai_flow_ui` | The page offers to connect a subscription when the quota is used up (browser, made-up Gemini) | Windows |
| `test_token` | The secret of a run - the pages and what they show only for a browser that came with it | Windows, Linux |
| `test_settings` | Saving the settings and the key - whole or not at all, a damaged file, two threads at once, no key without encryption | Windows, Linux |
| `test_gemini` | The connection to Gemini - every error Google gives, a stream that stops, is cut or is slow, at most two models for a live question | Windows, Linux |
| `test_offline_lecture` | No internet or a network that interferes mid-lecture - what the student is told, and a formula slide read once the connection is back | Windows, Linux |
| `test_contrast` | Colours - the pages use the tokens of DESIGN.md, and every colour pair keeps its contrast (computed) | Windows, Linux |
| `test_mcp` | The AI connector | Windows, Linux |
| `test_now` | What is happening right now, for the AI (now_watching.txt) - what it says during a live lecture, written whole, how often, and that it says when the lecture ended | Windows, Linux |
| `test_youtube` | A YouTube video, piece by piece - which video a link means, the player's reports, what the AI is told, and the lecture's files read and put in order (no YouTube) | Windows, Linux |
| `test_recorded` | The transcript of a recording, piece by piece - how it is cut, which part comes next, its file and progress (damaged or held), opened again, what the player and the AI are told | Windows, Linux |
| `test_course_ai` | The AI of each course | Windows, Linux |
| `test_review_p1` | Findings of the review of 16.11.2026 (P0/P1) - known bugs are listed, a fixed one must lose its mark | Windows, Linux |
| `test_review_p2` | Findings of the review of 16.11.2026 (P2) - the backup folder, settings log, report cleaner, uninstall, course names, glossary, player, tabs, headings, wording (the browser part runs where Edge or Chrome exists) | Windows, Linux |
| `test_review_1122` | Findings of the review of 22.11.2026 (P1) - the landing page menu stays hidden, the profile-kill helper spares a window opened during its pause | Windows, Linux |
| `test_button_freeze` | The floating button logs its errors and recovers from a stuck turn (the guards are in place) | Windows, Linux |
| `test_long_rename` | A rename that fails on a path over 260 characters keeps the lecture (Windows) | Windows, Linux |
| `test_courses` | The folders of the courses and the lectures - names, nothing outside the library, moving and deleting whole, the glossary, the syllabus file | Windows, Linux |
| `test_delete_privacy` | Deleting and hiding, as the pages ask for it - slide pictures for good, the pause and what is photographed, a lecture or a course deleted, moved or renamed | Windows, Linux |
| `test_monitor` | Which screen is photographed when there are two or more | Windows, Linux |
| `test_hardening` | Small hardening fixes - a context too long, a request too big, model order, a network in the way, a monotonic clock | Windows, Linux |
| `test_privacy_gate` | The privacy gate - 127.0.0.1 only, the secret of the run, another site or Host refused | Windows, Linux |
| `test_model_pins` | The pinned models and packages - a model that is not the pinned file is never used, requirements.txt matches pin_requirements.py | Windows, Linux |
| `test_gemini_limits` | The waiting times and limits of a question to Gemini - the real numbers and the sums, the models tried, the light model, the quota | Windows, Linux |
| `test_release_files` | The files of a release - one version number everywhere, the downloads pinned by SHA-256 the same way in every place | Windows, Linux |
| `test_parts` | The program's files (live_transcribe.py and its parts) - Hevanti's own Python finds them, what is said when one is missing, what a part may contain, all of them in the download, and the tests' stand-ins reach them | Windows, Linux |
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
| `test_lag_run` | The lag test's own verdict (tools/lag-test) - on the edge, a cut run, a piped path | Windows, Linux |
| `test_panopto` | Recordings from Panopto | Windows, Linux |
| `test_starting` | Starting a lecture, a video or a recording - what starts and with which course, what is refused, the offer of a recording, the model's download button (nothing is transcribed or downloaded) | Windows, Linux |
| `test_live_trouble` | A live lecture when something goes wrong - a piece that fails, a transcript held for a moment, other speakers, sleep, no sound, muted speakers, the last seconds (no model, no sound card) | Windows, Linux |
| `test_youtube_live` | Transcribing a YouTube video while it plays - the video's own times, a part watched again, jumps, a pause, double speed, a mark, going on another day (no YouTube, no model, no sound card) | Windows, Linux |
| `test_live_slides` | Slides in a live lecture and in a YouTube video - what is saved and listed, a pause, hidden parts, one window; the GPU's fast mode; a quarter of an hour of silence (no real screen, model or GPU) | Windows, Linux |
| `test_commands` | The pages' other commands - glossary, syllabus, a course as one file, backup, starting twice, folders, connecting an AI app, installs, the small settings (nothing is opened or installed) | Windows, Linux |
| `test_live_loop` | The live lecture loop - what is cut, written and kept; the device that disconnects; falling behind; the GPU (no model, no sound card) | Windows, Linux |
| `test_av` | Reading a recording with a new PyAV | Windows, Linux |
| `test_recording` | A recorded lecture - blocks, the watched part first, silence, the player's state and page (no model) | Windows, Linux |
| `test_course_guess` | Which course is the lecture about to start - from a window's title or the weekly schedule | Windows, Linux |
| `test_slides` | Slides and questions - only stable slides, a picture when a question begins, "what I missed" (3, 7, 15 minutes) | Windows, Linux |
| `test_smooth_capture` | Smooth screen capture - Desktop Duplication, and mss when it cannot (a video does not jump at every look) | Windows, Linux |
| `test_mac` | The Mac side (hevanti_mac.py) - here only what needs no Mac, and that Windows is left as it was; all of it runs in tests-mac.yml | Windows, Linux |

<!-- tests:end -->

In CI every test step runs through `tools/ci_step.py`: a time limit of its own (300 s; `--timeout` for a longer one), after which the test and everything it started are ended; a row per test (passed / failed / timed out, seconds) on the run's summary page; and `if: ${{ !cancelled() }}`, so one failing test does not hide the tests after it. A new test step in `tests.yml` follows the same pattern. On Windows the tests run in three jobs side by side (`matrix.shard`: `browser-a`, `browser-b`, `rest`, about 5-6 minutes each; Linux runs `rest`): a new browser test goes in the lighter browser half (`&& matrix.shard == 'browser-…'`), any other test in `rest`. After adding or renaming a test step, run `python tools/list_tests.py --write`.

**On a Mac:** `.github/workflows/tests-mac.yml` runs `tools/run_mac_tests.py` on GitHub's Macs: `test_mac` (the Mac side, for real) and every test above that needs no Windows and no browser. It is a workflow of its own because GitHub is sometimes out of free Macs, and a Windows release waits only for `tests.yml`. A test that checks Windows' own way of doing something runs there with `BZM_NO_MAC=1` (the list and the reasons are in `run_mac_tests.py`).

A test that puts a stand-in in the program (`L.log = ...`) calls `_parts.whole(L)` right after `import live_transcribe as L` (`tools/_parts.py`): the stand-in then reaches the parts of the program too (`hevanti_*.py`). A test that looks for something in the code reads `_parts.source()`, never `live_transcribe.py` alone. `test_parts` checks both.

`tools/scan_secrets.py` looks for a real key in the tracked files (CI). The packages of the installer are pinned with SHA-256 in `System/requirements.txt` (update it with `tools/pin_requirements.py`, then test); the downloads in `get_python.ps1`, `install_ocr.ps1` and `release.yml` are checked by SHA-256 too, and the release runs every test before it builds.

Free disk space never decides a test: Hevanti refuses a backup, an upload or a download when fewer than `DISK_SPARE` (500 MB) would be left, so a test that needs one of them to work wraps it in `_disk.free_space(_disk.ROOMY)`, and a test of the refusal in `_disk.free_space(_disk.FULL)` (`tools/_disk.py`). `HEVANTI_TEST_DISK_FREE_MB=50 python tools/test_core.py` runs a whole file as if the disk were nearly full (found 17.12.2026: a nearly full temp disk made `test_core` stop on a `KeyError` and hide the checks after it).

`tools/review_design.py` is a measurement review (overflow at narrow widths and at larger text, click targets under 24 px, controls with no name, focus rings, text contrast from the real colours; made-up data, changes nothing): run it before a design round.

Not in CI, run by hand on Windows: `test_mini_place.py` (opens a real window, needs Edge or Chrome), `test_quick_draft.py` (needs the Whisper model and a 60 s Hebrew clip), `bench_transcribe.py` (is transcription fast enough for live on this computer: below 1 means yes), `smoke_server.py` and `smoke_install.ps1` (an installed copy).

Real runs on Windows (learnt on 18-19.11.2026; the scripts are throwaway, not in the repo): a test copy is `live_transcribe.py --app` with its own `BZM_DATA_DIR` and `LOCALAPPDATA`, **always with the models junction** (a copy without it downloads the transcription model again, about 1.6 GB each time), the models are never removed (`rmdir` on the junction only), and the test copy's Edge windows, which are started with its own folder in their command line or whose parent has gone, are closed at the end. The speakers can carry a lecture by the Windows English voice (`System.Speech`, no download) or by Dvir Ross's video in a separate Edge. Look at windows with `PrintWindow` from a DPI-aware process (otherwise the picture is cut at 125%) and press things with a real mouse only after `WindowFromPoint` says the point is on the test copy's own window. Edge draws its own title bar inside the client area of an app window (about 30 DIP): the page starts below it. The embeddable Python ignores the current folder for `-c`: add the program folder to `sys.path`.

Tests cover logic, not a real lecture. On Roei's computer the computer-control screenshot tool minimizes windows that are not allowed, including a test copy's round button: look at a test copy's windows with `PrintWindow` instead, and never touch his own windows or library (a test copy gets its own `BZM_DATA_DIR` and `LOCALAPPDATA`; the models can be reached with a directory junction, removed with `rmdir`, never with `rm -rf`). A lecture to test with: Dvir Ross, YouTube `F1_uOZeYLVE` (CC BY, Hebrew, 43 min). Before a release, run `docs/real-lecture-test.md` on a real Windows computer. On a friend's computer with no GPU (the risk that was never measured), `docs/cpu-friend-test.md`: 45 minutes, in plain Hebrew, with a table to send back and how to read it (`tools/lag-test/` measures the same thing in more detail, but needs the repository on that computer). Run the relevant `tools/test_*.py` after every change and add a test for each bug fixed. If you touch the screenshots, the live loop, the marks or the floating window, say what you could and could not check without Windows.

## Subscriptions (Claude Code / Codex): by hand before a release

`test_cli` uses a made-up CLI. Finding a real install is tested on any OS (`cli_argv0`, `cli_winget_exe`, `cli_search_path` and `cli_shim_argv` take the folders and `windows=True`), against real files from a Windows install in `tools/fixtures/cli/`: npm's `codex.cmd`, winget's `codex-package.json`, `claude auth status` with the personal details replaced, and the `--version` lines. When an install looks different (a new layout, a new status output), replace the fixture with the new real file (personal details out) and fix the code until `test_cli` passes. Hevanti does not read `--version`; it reads `claude auth status` (JSON, `loggedIn`), the exit code of `codex login status`, npm's shim and winget's package file.

Not covered by any test: the real winget and npm installs, the real sign-in in the browser and a real plan. On a Windows computer with neither CLI (or a Windows user that never had them), about 30 minutes for both:

1. **Clean install, each way, each CLI:** winget (the "התקנה" button) and npm (`npm i -g @anthropic-ai/claude-code`, `npm i -g @openai/codex`), one at a time; remove it between (`winget uninstall`, `npm rm -g`). After each: settings → AI shows the CLI as found within a minute (or after "check"), with no restart of Hevanti. Write down `claude --version` / `codex --version` and, if the format of what Hevanti reads changed, update `tools/fixtures/cli/`.
2. **The "התקנה" button** with the CLI absent: it runs, the text says what is happening, it ends in "found" (or in a Hebrew error that says what to do), and no terminal window is left open.
3. **"התחברות":** the browser opens the company's sign-in; after signing in the page says it is connected without pressing anything else. Cancel the sign-in once: the page says so and does not stay "waiting".
4. **A question** from the floating window (Ctrl+Alt+Q) during a lecture or recording: the answer comes piece by piece, in Hebrew, and is about the last minutes.
5. **A slide with formulas** (a math slide on screen): its text is read through the subscription (formulas as `$...$` in the slide's text) and a question about it is answered from it.
6. **A model the plan does not have** (e.g. the advanced model on a basic plan): the question is still answered (Hevanti asks again with the CLI's own model, `cli_answer_start`), and no English error reaches the student.
7. **"ניתוק":** answers stop going through the CLI (back to the key, or "a key is a must" when there is none), and the choice stays after a restart of Hevanti.
8. In each step: no console window flashes, and `%LOCALAPPDATA%\Hevanti\cli` (Hevanti's own folder for the CLI) holds no file of the lecture afterwards.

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
