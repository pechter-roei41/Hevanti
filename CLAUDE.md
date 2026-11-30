# Hevanti (הבנתי)

Open-source (MIT) lecture companion for Israeli university students, Windows only. Current version 2.26 (released on 29.11.2026 as the tag `v2.26`, its installer scanned on VirusTotal the same day: 0 of 62 engines; before it v2.25 of 29.11.2026, v2.24 of 29.11.2026, v2.23 of 26.11.2026, v2.22 of 19.11.2026 and v2.21 of 12.11.2026, which holds 2.20 too. The history was rewritten on 12.11.2026, so older commit hashes quoted elsewhere no longer exist).

It transcribes a lecture on the student's computer (Hebrew or English, live or recorded), saves a picture of every new slide, and has two core features:
- **The floating window** (`mini.html`, Ctrl+Alt+Q, or the round button at the screen edge, which stays while the window is open and turns to an X that closes it): always on top, also over a full-screen lecture. Type a question (the box is one line, grows to four, Enter sends, Shift+Enter is a new line; a small round arrow inside the box also sends, and is the stop button while an answer comes), get an answer based on the last minutes and the slide on screen; "more details" / "give an example" stay in view at the bottom of the last answer; with no question yet the area offers two example questions. The window's opacity is `mini_opacity` (default 80%, a slider in the settings). Three "what did I miss" buttons (3, 7, 15 minutes). Its title row is the course, a yellow ★ and a "⋯" menu (new conversation when the box holds one, to the app, stop recording / start a new lecture, close Hevanti).
- **Marks:** one click on ★ (or Ctrl+Alt+M) marks the moment. Each mark is listed later with what was said just before it, and opens 8 seconds earlier (`MARK_LEAD_S`).

Answers come from Gemini, called straight from the student's computer with the student's own free API key. There is no Hevanti server, no AI of our own and no key of ours.

Read before larger changes:
- `PRODUCT.md`: users, purpose, positioning
- `DESIGN.md`: visual system ("The Open Notebook": cream paper, white cards, one green action, yellow only for marks)
- **Private notes, not in this repository (since 12.11.2026):** `TASKS.md` and `DECISIONS.md` live only on Roei's computer, in `C:\Users\רועי\hevanti-private\` (outside every repo, so they are never pushed). Read them from there; if that folder is not among the session's folders, ask Roei to add it. Never copy them into the repo, a worktree or a PR, and never quote their content in a commit message, PR text or public file.
  - `TASKS.md`: open work, split between Roei's tasks (what Claude cannot do) and Claude's. **Update it whenever a task opens or closes.**
  - `DECISIONS.md`: what was decided and why (Hebrew, dated). **Add every new decision there.** It is the project's memory.
  - The same folder holds `backup/` (git bundles and copies from before the files left the history). `.gitignore` lists both names, so a stray copy in the repo folder is never committed.
- `README.md`: features, privacy, file map
- `docs/distribution.md`: how it is spread. `docs/real-lecture-test.md`: the manual checklist before each release.
- `CODE_SIGNING.md`: signing and release policy (SignPath application was declined for lack of users; the installer is unsigned for now)

## Working copy and what goes to GitHub (since 12.11.2026)

- The repository was moved on 12.11.2026 (same name `pechter-roei41/hevanti`, clean history; the old one is the private `hevanti-old`, to be deleted by Roei). Work only in `hevanti-new`. Older folders (`hevanti-repo`, `hevanti-floating`, `hevanti-tasks`, `hevanti-untrack`) hold the old history: never push from them. Commit hashes from before that date no longer exist.
- **Push (in a branch and a PR):** code, tests, pages, `VERSION.txt`, `README.md`, `PRODUCT.md`, `DESIGN.md`, `CLAUDE.md`, `docs/`, `site/`.
- **Never push or put in a PR, commit message or public text:** `TASKS.md`, `DECISIONS.md` and anything copied or quoted from them (prices, plans for a paid product); lecture folders; keys. Roei's personal e-mail address must not appear in commits: commit with the GitHub no-reply address (`git config user.email` in this repository is set for that).
- Update the private `TASKS.md` and `DECISIONS.md` (see the first list above) as before: they are the project's memory, only not in the repository.
- Pushing is Roei's call; open a PR, do not merge or force-push without asking.

## Before and after every change

Before any change to code (except fixing a wording or a comment), write to Roei in plain Hebrew, with no technical terms:
1. What changes, in one sentence.
2. What else may be affected. Find it, do not guess: search every place that uses the function, variable, CSS class or `/api/` address that changes, in all of `live_transcribe.py`, `app.html`, `mini.html`, `quick.html`, `player.html`, `ask.js`, `hevanti_mcp.py`.
3. Which existing tests cover it, and which are missing.
4. What cannot be checked without Windows.
5. Whether it touches a protected area (next section).

Then wait for Roei's approval, and only then change.

After the change: run the relevant tests, then every test that runs on Linux. Report each item of the list as checked and passed, checked and failed, or cannot be checked here. If something breaks, fix it or revert it; never go on to the next change with something broken.

One change at a time. A request with several things is split into separate changes, each with its own list.

## Protected areas

Touch a protected area only after Roei's explicit approval that names the area. If a request cannot be done without touching one, stop and say so before changing anything. In the code, the main functions and classes of each area carry the comment `# PROTECTED(<area>): see CLAUDE.md` (a comment only; keep it when editing, and add it to new main code in an area).

1. **settings**: saving the settings and the key: `save_settings`, the `.bak` and `.corrupt` files, DPAPI, `SecretError`.
2. **privacy-gate**: the privacy gate of the server: `127.0.0.1`, `X-BZM`, the cookie from `?bzm=`, `AppServer._gate`.
3. **marks**: ★, Ctrl+Alt+M, `MARK_LEAD_S`, `yt_mark`.
4. **floating-window**: the floating window and the round button: `mini.html`, `show_open_app_window`, `_button_keeps_running`.
5. **audio**: sound capture and the sound queue: WASAPI loopback, `AudioQueue`, `SILENCE_RMS`, `QUIET_RMS`.
6. **screenshots**: `ScreenWatcher`, `SlideJudge`, finding the window (DWM), painting windows grey, `pick_lecture_monitor`.
7. **models**: the pinned models and versions: `MODEL_PINS`, `requirements.txt`, the SHA-256 checks.
8. **gemini-limits**: `GEMINI_LIVE_MODELS`, `PROBE_LIVE_S`, the waiting times.
9. **release**: the version number and the release process.

## Principles (do not break without asking Roei)

- **Settings and the key are saved whole or not at all.** `save_settings` writes a temporary file, then replaces, under one lock; a damaged `settings.json` is kept as `.corrupt` and the last good `.bak` is used, never read as "no settings" quietly. On Windows a key that cannot be encrypted (DPAPI) is **not saved** (`SecretError`, "לא הצלחתי להצפין את המפתח"); never add a quiet fall back to plain text.
- **No server, no AI of our own.** Gemini through the student's key (stored encrypted, Windows DPAPI), or copy the question to the student's own AI app. A paid AI subscription does not give API quota, so subscribers work through their app, not through the key.
- **Privacy:** transcripts and screenshots stay on the computer. The server listens on `127.0.0.1` only, and commands need the page's `X-BZM: 1` header (another site cannot drive Hevanti). Since 2.21 the pages and everything they show (transcripts, pictures, state) are also given only to a browser that came with the secret of the run: every window is opened with `?bzm=<secret>` (`APP.link`), which becomes an HttpOnly cookie, so another site or another Windows user on the computer gets 403 (a program running as the same Windows user can still read the secret in `%LOCALAPPDATA%\Hevanti\app.json`, which a second launch needs: an accepted compromise, and the docs say so) (`AppServer._gate`; `BZM_NO_TOKEN=1` turns it off for tools that read the API). The commands (POST) need the same cookie and `X-BZM`. One exception, `/send` (`SEND_PATH`, 30.11.2026): the Panopto bookmark runs in the student's own browser tab, which has no secret, so `/send?rec=<https link>` is open without it; it can only offer that link (the question at home says it came from a link, nothing starts without the student), shows nothing back and hands out no cookie (`App.receive_link`; an old bookmark's `/#rec=` is passed on to it by the refusal page). Nothing leaves without a student action. Cloud sync is off by default. No telemetry. "Report a problem" only shows text to copy (no key, no transcripts, no user name); the student sends it themselves, in a GitHub issue, or in an e-mail when `REPORT_EMAIL` is set (a mail window opens and the text is on the clipboard: Hevanti sends nothing). `REPORT_EMAIL` is the support address of Hevanti (hevanti.support@gmail.com); if it is ever empty, no e-mail option is shown.
- **Works on an ordinary laptop:** no discrete GPU, little memory. No local AI model by default. Without a GPU, a small ivrit.ai Zipformer drafts what is being said right now (Hebrew live only).
- **Colour is computed, not estimated.** Colours come from `DESIGN.md`; `tools/contrast.py` and `tools/test_contrast.py` check that the pages use those tokens and that every pair keeps 4.5:1 (text) or 3:1 (graphic), light and dark. Add a pair there for any new colour combination. **One solid-green control per screen** ("answer here" on the live and lecture screens; the lecture card on home); the others are ghost buttons. Yellow is only the ★ mark (the star, and the `mark-line` band behind a marked transcript line); the `now-line` is the line being played or opened.
- **Do not promise a price.** No "free" claims about Hevanti itself (decided 8.11.2026). Descriptions of Google's free key and quota are fine.
- **Do not invent what the lecturer said.** The tutor instructions say so, and the student's personal instructions (up to 500 characters) cannot override it.
- **Hebrew first, right-to-left.** UI and in-app guide in Hebrew; README, code comments and this file in English.
- **YouTube:** play in the official player inside the app. Never download.
- **Audio:** the computer's output only (WASAPI loopback), never the microphone.
- **Screenshots:** if the Hevanti window cannot be located (DWM frame), do not capture. Never guess. AI windows and Hevanti's own windows are painted grey so an answer is not saved as a slide.
- **Windows only** (decided 29.10.2026). No other platforms.
- **Liability:** provided as is. Each user checks their institution's and lecturer's rules. We keep no list of what is allowed where.
- **Most of the code was written with AI,** so tests and a real run before a release matter.

## How it runs

- `Hevanti.bat` (or the installed shortcut) starts `System/Program/live_transcribe.py --app`, which serves the app at `http://127.0.0.1:8765/` and opens it in Edge or Chrome app mode (`--app=`). What opens first: the quick-start window (`quick.html`, a small window in the middle of the screen with its own browser profile, titled "הבנתי · חלון התחלה מהירה" with the logo: course, or a new one made there, kind of lecture, "Start" runs the transcript in the background, "Open the app" shows the home screen, in the window that is already open if there is one) when `quick_start_wanted()` says so (Windows, the student agreed once, there is a key, no GPU install running or failed, nothing running, not turned off in the settings, no file or view asked for); otherwise the home screen, and the black window says why. A lecture that started with no course offers the course named on its first slide (`suggest_course_from_slide`, local Tesseract, offered in the floating window and the live view, never applied by itself); the course of a recording lecture can be changed (`set_lecture_course`), and the lecture folder moves there when it is saved (`run_live`, after the end of the transcript is written). A recorded lecture with video and no course gets the same offer in the floating window (since 30.11.2026); taking it moves the recording's folder when its session is over (`App._run` with `change_lecture`, after `run_recording` waited up to `REC_MOVE_WAIT_S` for the transcription and slides in the background; if they are still running it stays and the black window says so). With no course the floating window's title shows the recording's name. A minimized black window stays open; closing it stops Hevanti. Nothing starts recording until the student presses a button.
- Server: standard-library HTTP server in `live_transcribe.py` (`AppServer`, `App`). The page talks to `/api/...`. One page runs everything.
- Transcription: faster-whisper with `ivrit-ai/whisper-large-v3-turbo-ct2`. The sound waits in an `AudioQueue` with a ceiling (7,000 buffers, about 5 minutes; past it the oldest is skipped down to about the last minute, and Hevanti says how many seconds). The floating window shows "מאחר ב-N שניות" over 10 seconds, in the row of "what did I miss", at its left; it goes back to 0 when nothing waits to be transcribed. There is no automatic catch-up on the CPU yet (decided to wait for a measurement on a real laptop). Models go to `%LOCALAPPDATA%\Hevanti\models` (under its short 8.3 name, which is ASCII for CTranslate2; moved there from the shared `%PUBLIC%\whisper_models` on the first start of 2.21, or kept there when Windows has no short names), at a pinned version with the SHA-256 of `model.bin` (`MODEL_PINS`). NVIDIA GPU is detected at start and offered as a one-time install; CPU otherwise. Course name and glossary terms are given to the model as hotwords. The capture follows the playback volume of the speakers: a chunk below `SILENCE_RMS` (0.0002) is skipped, and after 45 s of sound that is only very quiet (`QUIET_RMS`) Hevanti says so (`quiet_sound_warning`; found at 6% volume, 15.11.2026).
- Slides: `ScreenWatcher` and `SlideJudge`. With more than one screen the screen is picked from the windows in view (`pick_lecture_monitor`: lecture-like programs weigh more, Hevanti and AI windows never count, it stays put unless another screen is clearly more of a lecture); `LT_MONITOR` fixes it; one-window mode finds its window on any screen. A slide is saved only when stable (live: about 6 seconds without movement), plus one picture when the student starts typing a question. OCR offline with Tesseract; formulas and handwriting go to Gemini as LaTeX, only for slides that are not clearly plain printed text.
- Gemini: the model that answers is picked by what responds today (checked once a day, cached in `gemini_models.json`, with the key's mark, not the key). Model names change often. Quota: a model that hit it rests a minute. A live question tries at most 2 models (`GEMINI_LIVE_MODELS`, plus the light one once more when the quota stopped them, and `PROBE_LIVE_S` = 8 s at most to find which models answer) and gives up within 25 s of waiting for the answer to start (90 s for a whole-lecture task); the start limit and the silence limit between pieces (45 s) are separate. A blocked or cut answer shows a ⚠ line with Google's reason. Each question is logged without its content in `tokens.jsonl` under `%LOCALAPPDATA%\Hevanti`.
- Lecture sources: live (Hebrew or English), recorded (file, drag and drop, link; Panopto and others), YouTube (official player, `YtClock`/`YtNow`; slides are photographed from the player's place on the screen, found by the window title: Edge puts direction marks around a Hebrew title, so every title match goes through `is_page_title` or strips them; ★ and Ctrl+Alt+M write a mark at the video's time, `yt_mark`). Recordings play in `player.html`, which reports the position back.

- One app window, and how a window is asked to go somewhere: `show_open_app_window()` finds the app window that is already open (`_APP_WIN`, and its title must be a page title: `is_page_title`), brings it to the front (restored from the taskbar if minimized), and the server puts a request in `/api/app` (`go`: `{"view": "settings" | "rec" | "home" | "live" | "yt" | "player", "n": N}`); the open page reads each number once (the first number it sees is only remembered, so an old request is never replayed) and goes to that screen (`render`, in `app.html`). `App.go_app(view, rel)` does both, or opens one window at `rel` when there is none. Used by `open_settings` ("paste a key" in the floating window), `quick_open_app` ("open the app" in the quick-start window) and `show_app` ("to the app" in the floating window's menu: the server picks the screen from the running session). Never open another app window without asking `show_open_app_window()` first.
- "Start a lecture" at home asks for the quick-start window with `minimize_app`; the app steps aside only after the quick-start page has said it drew itself (`quick_ready`, `QUICK_READY`, at most `QUICK_READY_WAIT_S` seconds after the window appears): a new browser window is blank for a moment.

## Where things live

- Data: installed with `Hevanti-Setup.exe` → `Documents\הבנתי` (an earlier ZIP library is kept if found); ZIP → next to `Hevanti.bat`. `BZM_DATA_DIR` overrides. Local state (browser profile of the floating window, usage counts, `data_dir.txt`) → `%LOCALAPPDATA%\Hevanti`.
- Library: `הקורסים שלי/<course>/<lecture>/` with `<lecture>.txt`, `שקופיות/`, and `שאלות ותשובות.md`. Per course: syllabus, glossary, and hidden `AGENTS.md`, `GEMINI.md`, `CLAUDE.md` for AI apps. `now_watching.txt` says what is happening right now. (Older name: `ההרצאות שלי`, renamed on first start.)
- Errors: `System/error_log.txt`; `System/loading_stuck.txt` only if loading the model hangs.
- Developer-only run log: with the environment variable `HEVANTI_RUN_LOG=1` (set on Roei's computer only; a student never has it) everything the black window prints is also written, scrubbed, to `%LOCALAPPDATA%\Hevanti\run_log.txt` (the previous run is `run_log.old.txt`). Read it after a report of something odd; it is never packaged or pushed.

## Layout

- `System/Program/live_transcribe.py` (~11,500 lines): the whole computer side. Sections are marked with `# ----------` comments: settings, audio, model, QuickDraft, screenshots, OCR, MathReader (Gemini reads slides), the tutor, ScreenWatcher, YouTube, courses, AI connection, floating window and button, update check, recordings, the app and server, library, course guessing, `main`.
- `System/Program/app.html` (the app: the home page is "first time" (no key and no paid AI, or the first-run steps) or a regular day, the same with or without a lecture: a lecture that runs only puts the button "למסך ההרצאה" in place of the two start buttons (30.11.2026); it never starts a lecture, every "התחלת הרצאה" opens the quick-start window; top tabs בית · הקורסים שלי · איך משתמשים · הגדרות; views for live, YouTube, a saved lecture, a course), `mini.html` (floating window), `quick.html` (quick-start window), `player.html` (recording player), `ask.js` (the ask box, shared). `media/teaser.mp4` and its poster (the 40-second video), `fonts/` (Secular One, Assistant, OFL), `katex/` (formulas).
- Settings page tabs (`SET_TABS` in `app.html`): מפתח · התאמת התשובות · צילום וטשטוש · נגישות · מתקדם · פרטיות.
- `System/Program/hevanti_mcp.py`: MCP server, standard library only. Tools `now`, `transcript`, `slide`, `search`, `moment`, `lectures`; prompts `exam`, `summary`, `find_moment`. Every tool takes `course`. Claude for desktop, Codex and `agy` connect to it. Optional cloud sync (Google Drive / OneDrive) for AIs that cannot read the computer.
- `System/Program/course_terms.json`: suggested glossary per course name (55 courses).
- `CHANGELOG.md`: short English history; `docs/building.md`: running from source and building the packages.
- `System/VERSION.txt`: release notes in Hebrew, newest first. Setup and removal: `Install.bat`, `System/get_python.ps1`, `System/install_ocr.*`, `System/install_gpu.bat`, `System/uninstall.bat`.
- Packaging: `tools/build_zip.py`, `tools/build_setup_dir.py`, `installer/hevanti.iss` (Inno Setup). Workflows: `tests.yml`, `release.yml` (tag `v*` builds the ZIP and the installer), `installer-smoke.yml` (installs on a clean Windows runner; runs only when `installer/**`, the setup build/smoke tools or the workflow change, so a merge of pages-only changes does not start it, use `gh workflow run installer-smoke.yml --ref <branch>`).
- Design files for the Impeccable tool: `.impeccable/config.json`, `design.json` (shared). Private ones are ignored.

## The in-app guide ("איך משתמשים")

It lives in `app.html`, section `#vHow`; there is no online guide any more (removed 16.11.2026). Parts: video (40 seconds, `media/teaser.mp4`), חיבור לתשובות, בהרצאה, אחרי ההרצאה, מראה ונגישות, פרטיות, משהו לא עובד. The video credits Dvir Ross (CC BY). **When a feature, a button, a shortcut or a setting changes, update the guide, the README, `PRODUCT.md` and `VERSION.txt` in the same change.** The video is made again if the flow it shows changes. Keep the app's wording simple and in Hebrew, with as little English as possible.

Shortcuts (global, registered with `RegisterHotKey`): Ctrl+Alt+Q floating window, Ctrl+Alt+M mark ★, Ctrl+Alt+P pause screenshots (transcription continues). The action of a shortcut and its beep run on their own thread, so a slow one cannot stop the listening. A mark made with the keyboard shows "★ סומן" in the floating window (`APP.mark_n` in `/api/app`) or above the round button when the floating window is closed (a native window drawn with Pillow). The round button now stays for as long as Hevanti runs (`mini_button_wanted` is true unless the setting is off; 12.11.2026); the red dot shows only a live lecture being recorded. While it is on, closing the app window does not close Hevanti (`_button_keeps_running`): it closes with the black window. "התחלת הרצאה חדשה" (in the floating window's "⋯" menu when no lecture runs) closes the floating window and opens the quick-start window on the side. A small window left open from an earlier run reloads itself (`RUN_ID`).

## Running the app to check the UI (works on Linux)

The server and every page run on Linux; only the Windows-specific parts (hotkeys, the floating button, DPAPI, window capture, audio capture) do not. Verified on 10.11.2026 with a seeded library:

```
mkdir -p /tmp/h/data/"הקורסים שלי"/"קורס בדיקה"/"הרצאה 1" /tmp/h/local
# put a "<lecture>.txt" with lines like "[09:01:00 | +0:01:00] text" in the lecture folder
PYTHONUTF8=1 BZM_NO_BROWSER=1 BZM_DATA_DIR=/tmp/h/data LOCALAPPDATA=/tmp/h/local python3 System/Program/live_transcribe.py --app &
```

Then open `http://127.0.0.1:8765/` (and `/mini` for the floating window) with Playwright (`require('playwright')`, Chromium, no install needed in the cloud container). Notes:
- With no key the home page is its "בואו נתחיל" state (no modal any more; the key can be skipped by saving `math={"plan": "paid"}` in the test library's settings or `has_key` in a faked `/api/app`).
- Top tabs are `[data-nav="home|courses|how|settings"]`; settings tabs are `#setTabs > *`; the course page opens from the "דף הקורס" button on the home page.
- Without a Gemini key the home page is "בואו נתחיל" and the top bar says "חסר מפתח". No network or model is needed to render any page.
- The console output looks reversed on Linux (Hebrew without bidi), which is harmless.
- Stop it with `pkill -f "live_transcribe.py --app"`. A real lecture, the transcript, the answers and the Windows features cannot be checked this way.

## The how-to video

`System/Program/media/teaser.mp4` (poster `teaser-poster.jpg`): 40 s, 1920x1080, **no audio**, captions on screen, 5.5 MB (filmed again for 2.23 with the new floating window; its end was filmed again on 29.11.2026). It shows a full-screen lecture, the green round button at the bottom right, a question and its answer, "מה פספסתי" (7 minutes), a ★ with "★ סומן", then the home page after the lecture with its marks, and a mark opened in the transcript on its yellow `mark-line`. No frame shows a version number: the app's top bar is kept out of every shot. The lecture is by Dvir Ross (CC BY), credited under the video and on the website; the lecturer's face is blurred. It is served at `/teaser.mp4` and `/teaser.jpg` and is the only video in the app and on the site.

The earlier one-minute video (`howto.mp4`, version 2.20, with clickable chapters) was removed on 15.11.2026. Its recording tools were removed too; the teaser was made outside the repository.

If the flow the teaser shows changes (a button, the quick-start window, the floating window), make it again and check every frame for anything personal first.

## Testing

Plain Python scripts, no pytest. Each prints `all passed` or the failures and exits non-zero. Set `PYTHONUTF8=1` (Hebrew, Windows).

```
python -m pip install numpy pillow
python tools/test_core.py
python tools/test_mcp.py
python tools/test_course_ai.py
```

`.github/workflows/tests.yml` runs these on Windows and Linux: `test_core`, `test_contrast` (colours and contrast, computed from DESIGN.md), `test_settings` (saving settings and the key, deleting every copy of it), `test_gemini` (every error Google gives, a stream that stops or is cut, the limits), `test_ai_flow` (the question to Gemini from the sound to the answer, with a made-up Gemini), `test_mcp`, `test_course_ai`, `test_quota`, `test_youtube_rect`, `test_stop`, `test_panopto`, `test_live_loop`, `test_recording`, `test_course_guess`, `test_slides`, plus `test_av` (needs `av` and `faster-whisper`). `test_core` also covers the quick-start decision and its commands, the floating button and the report; `test_core_ui.py`, `test_design3.py` (the decisions of design round 3 stay: one solid green at home, two selected shapes, the lecture menu, the split settings tabs, the report dialog holds the tool's messages), `test_narrow.py` (320 px: no sideways scroll on any screen, light and dark; the focus ring of the floating window) and `test_mini_send.py` (the floating window's round send arrow, the box growing to four lines, Enter and Shift+Enter, the follow-ups at the end of the last answer) and `test_ai_flow_ui.py` (the page offers ChatGPT/Gemini/Claude when the quota is used up) need Playwright and Edge, so they run on Windows only; elsewhere set `HEVANTI_TEST_CHROMIUM=<path to a Chromium>` and install the `playwright` Python package.

`test_modals.py` (every dialog works with the keyboard), `test_home_modes.py` (the states of the home page: which one shows, the same home with a lecture running or saved plus only "למסך ההרצאה", one green and one shadow each, 320 px) and `test_review_222.py` (the saved course at home when `/api/app` or `/api/library` answers late, the top bar at 390 px, settings details) run with the browser tests. `tools/scan_secrets.py` looks for a real key in the tracked files (CI). The packages of the installer are pinned with SHA-256 in `System/requirements.txt` (update it with `tools/pin_requirements.py`, then test); the downloads in `get_python.ps1`, `install_ocr.ps1` and `release.yml` are checked by SHA-256 too, and the release runs every test before it builds.

`tools/review_design.py` is a measurement review (overflow at narrow widths and at larger text, click targets under 24 px, controls with no name, focus rings, text contrast from the real colours; made-up data, changes nothing): run it before a design round.

Added on 29.11.2026 (they run on Linux and Windows in CI; need `playwright` and Chromium, `python -m playwright install --with-deps chromium`; elsewhere set `HEVANTI_TEST_CHROMIUM`):
- `test_api_smoke.py`: every GET under `/api` that the pages use answers 200 with valid JSON for a browser with the right cookie, 403 without it; a POST without `X-BZM` is refused.
- `test_pages_console.py`: opens every screen (home in its four states, my courses, a course page, a saved lecture, the guide, every settings tab, `/mini`, the quick-start window, the player) and fails on a JavaScript error or a failed request (requests to other sites are blocked and ignored).
- `test_visual.py`: a picture of every screen of the previous test, light and dark, at 1280 and 390 px, compared with `tools/snapshots/` (difference over about 0.5% of the pixels fails; the difference picture is saved in `tools/snapshots/diff/`, and CI uploads it). `--update` rewrites the saved pictures. A picture with no saved one only warns. The pictures must be made on Linux in CI, not on a Windows computer: run the workflow `snapshots` by hand (Actions, Run workflow), download its artifact `snapshots`, put the files in `tools/snapshots/` and commit them.
- **An intended design change = run `--update`, and attach the pictures from before and after to the PR.**

Not in CI, run by hand on Windows: `test_mini_place.py` (opens a real window, needs Edge or Chrome), `test_quick_draft.py` (needs the Whisper model and a 60 s Hebrew clip), `bench_transcribe.py` (is transcription fast enough for live on this computer: below 1 means yes), `smoke_server.py` and `smoke_install.ps1` (an installed copy).

Real runs on Windows (learnt on 18-19.11.2026; the scripts are throwaway, not in the repo): a test copy is `live_transcribe.py --app` with its own `BZM_DATA_DIR` and `LOCALAPPDATA`, **always with the models junction** (a copy without it downloads the transcription model again, about 1.6 GB each time), the models are never removed (`rmdir` on the junction only), and the test copy's Edge windows, which are started with its own folder in their command line or whose parent has gone, are closed at the end. The speakers can carry a lecture by the Windows English voice (`System.Speech`, no download) or by Dvir Ross's video in a separate Edge. Look at windows with `PrintWindow` from a DPI-aware process (otherwise the picture is cut at 125%) and press things with a real mouse only after `WindowFromPoint` says the point is on the test copy's own window. Edge draws its own title bar inside the client area of an app window (about 30 DIP): the page starts below it. The embeddable Python ignores the current folder for `-c`: add the program folder to `sys.path`.

Tests cover logic, not a real lecture. On Roei's computer the computer-control screenshot tool minimizes windows that are not allowed, including a test copy's round button: look at a test copy's windows with `PrintWindow` instead, and never touch his own windows or library (a test copy gets its own `BZM_DATA_DIR` and `LOCALAPPDATA`; the models can be reached with a directory junction, removed with `rmdir`, never with `rm -rf`). A lecture to test with: Dvir Ross, YouTube `F1_uOZeYLVE` (CC BY, Hebrew, 43 min). Before a release, run `docs/real-lecture-test.md` on a real Windows computer. Run the relevant `tools/test_*.py` after every change and add a test for each bug fixed. If you touch the screenshots, the live loop, the marks or the floating window, say what you could and could not check without Windows.

## Conventions

- Follow `DESIGN.md` for any UI change: light and dark themes, and the accessibility options (text size, high contrast, no motion, screen reader, keyboard-friendly floating window).
- A change to the floating window must be checked at the screen edge, on a full-screen lecture, and with mixed display scaling.
- Be careful with Gemini quota: a new automatic call costs the student's free quota. Prefer the lite model for reading slides, and keep question context to the last 5 minutes.
- User-visible Hebrew should read as natural Israeli Hebrew.
- Never commit lecture folders (`הקורסים שלי/`, `ההרצאות שלי/`), `transcripts/`, `screenshots/`, `System/python/`, `mini-profile/`, or `.claude/`, `.agents/`, `.codex/`.
- Commits: short English subject. Releases are tags `v*` on `main`.

## Releasing a version

The version number is in several places; change them together:
1. `VERSION` and `VERSION_DATE` in `System/Program/live_transcribe.py` (the update check compares against the latest GitHub release, so never go below the current number).
2. `installer/hevanti.iss` (the comment line and `AppVersion`).
3. `System/VERSION.txt` (new "מה חדש" block on top, and the header line and date).
4. `README.txt` (the version line).
5. README's VirusTotal line (version, link, hash) only after a new scan of the new installer.
6. A dated entry in the private `DECISIONS.md` (see above) for any decision behind the release.

Then run the tests, do the real-lecture checklist, and tag `v<version>`.
