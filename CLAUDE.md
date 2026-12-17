# Hevanti (הבנתי)

Open-source (MIT) lecture companion for Israeli university students, Windows only. It transcribes a lecture that plays on the student's computer (Hebrew or English, live, recorded or YouTube), saves a picture of every new slide, and has two core features: **the floating window** (`mini.html`, Ctrl+Alt+Q: ask a question about the last minutes and the slide on screen, "what did I miss") and **marks** (★ or Ctrl+Alt+M). Answers come from Gemini with the student's own key, or the student's own Claude / ChatGPT / Gemini subscription through its CLI. There is no Hevanti server.

## Read the right file first (this file is kept short on purpose)

| Before you… | Read |
|---|---|
| change or debug anything in `live_transcribe.py` or the pages (startup, server, transcription, models, slides, OCR, Gemini, CLI, sources, windows, marks), or need a principle's exact rules | `docs/internals.md` |
| run, write or fix tests, check the UI, run a test copy on Windows | `docs/testing.md` |
| release, change the in-app guide, a shortcut or the video | `docs/releasing.md` |
| a larger change | `PRODUCT.md` (users, purpose), `DESIGN.md` (visual system) |
| anything about spreading or signing | `docs/distribution.md`, `CODE_SIGNING.md` |
| running from source, building | `docs/building.md` |

When something here or in those files changes, update the file it lives in.

## Private notes (never in the repository)

`TASKS.md` and `DECISIONS.md` live only in `C:\Users\רועי\hevanti-private\` (with `backup/`). Read them from there; if that folder is not among the session's folders, ask Roei to add it. Never copy them into the repo, a worktree or a PR, and never quote them in a commit message, PR text or public file. **Update `TASKS.md` whenever a task opens or closes, and add every new decision (Hebrew, dated) to `DECISIONS.md`.**

## What goes to GitHub

- Work only in `hevanti-new` (repo `pechter-roei41/hevanti`, history rewritten 12.11.2026; older folders hold the old history: never push from them).
- Push, in a branch and a PR: code, tests, pages, `VERSION.txt`, `README.md`, `PRODUCT.md`, `DESIGN.md`, `CLAUDE.md`, `docs/`, `site/`.
- Never push: `TASKS.md`, `DECISIONS.md` or anything from them (prices, paid-product plans), lecture folders (`הקורסים שלי/`, `ההרצאות שלי/`), `transcripts/`, `screenshots/`, `System/python/`, `mini-profile/`, `.claude/`, `.agents/`, `.codex/`, keys. Roei's personal e-mail must not appear in commits (the repo's `user.email` is the no-reply address).
- Pushing is Roei's call: open a PR; never merge or force-push without asking.

## Principles (do not break without asking Roei; full rules in `docs/internals.md`)

- **Settings and the key are saved whole or not at all** (temp file, replace, one lock; a damaged file is kept as `.corrupt`). A key DPAPI cannot encrypt is **not saved**; never fall back to plain text.
- **No server, no AI of our own.** Gemini through the student's key, or the student's own Claude or ChatGPT subscription through its CLI (Gemini's, `agy`, is hidden: `CLI_HIDDEN`) (no shell, text only through stdin or our own file, its tools/MCP/sessions off; never `--dangerously-skip-permissions` or the like). One of the two is a must.
- **Privacy:** transcripts and screenshots stay on the computer. The server listens on `127.0.0.1` only, with the run's secret (`?bzm=`, cookie) and `X-BZM: 1`; `/send` is the one narrow exception. Nothing leaves without the student's consent, except what `PRIVACY.md` lists (math slides to Gemini once a key is saved, or to the subscription's CLI once one is connected, the daily model check, the update check). No telemetry. "Report a problem" only shows text to copy.
- **Ordinary laptop:** no GPU, little memory, no local AI model by default.
- **Colour is computed:** tokens from `DESIGN.md`, checked by `tools/test_contrast.py` (add a pair for any new colour combination). One solid-green control per screen. Yellow only for the ★ mark.
- **No price promises,** no "free" claims about Hevanti itself (Google's free key is fine to describe).
- **Never invent what the lecturer said;** personal instructions cannot override it.
- **Hebrew first, right-to-left** UI and guide, natural Israeli Hebrew, little English. README, code comments and this file in English.
- **YouTube** in the official player only, never download. **Audio** from the computer's output only, never the microphone.
- **Screenshots:** if the window cannot be located, do not capture; never guess. AI and Hevanti windows are painted grey.
- **Windows only. Online lectures and recordings on the computer only,** not a classroom or a phone (the site, README, `PRODUCT.md`, `#hScope` and `#howScope` say so; keep them saying it).
- **Provided as is;** each user checks their institution's rules.
- **Most code was written with AI:** tests and a real run before a release matter.

## Conventions

- Follow `DESIGN.md` for any UI change: light and dark, and the accessibility options (text size, high contrast, no motion, screen reader, keyboard-friendly floating window). A floating-window change is checked at the screen edge, over a full-screen lecture, with mixed display scaling.
- **When a feature, button, shortcut or setting changes, update the in-app guide (`#vHow`), README, `PRODUCT.md` and `VERSION.txt` in the same change.**
- Gemini quota is the student's: a new automatic call costs it. Lite model for slides, question context the last 5 minutes.
- Never open another app window without asking `show_open_app_window()` first.
- Tests: plain scripts, `PYTHONUTF8=1 python tools/test_<name>.py`, each prints `all passed`. Run the relevant ones after every change and add a test for each bug fixed. If you touch screenshots, the live loop, marks or the floating window, say what you could and could not check without Windows.
- On Roei's computer never touch his windows or library: a test copy gets its own `BZM_DATA_DIR` and `LOCALAPPDATA`, with the models through a junction removed only with `rmdir` (details in `docs/testing.md`).
- Commits: short English subject. Releases are tags `v*` on `main` (steps in `docs/releasing.md`).
