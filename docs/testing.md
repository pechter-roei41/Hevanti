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
