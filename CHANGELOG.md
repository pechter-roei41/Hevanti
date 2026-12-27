# Changelog

Short, in English. The full notes, in Hebrew, newest first, are in `System/VERSION.txt` (the app shows them too). The released
version is on [GitHub Releases](https://github.com/pechter-roei41/hevanti/releases); 2.20 and 2.21 were never released apart.

## Next version (not released)

- **Time-axis look:** one look for the app, the quick-start window, the floating window and the player (`DESIGN.md`, "The Time Axis"): cream ground, a green band on top, lines instead of cards. The axis shows slides, ★ and questions, and is one slider for the mouse, the keyboard and a screen reader. `/api/library` entries carry `slides_at` and `marks_at`. High contrast also strengthens lines and muted text in the dark theme. Test: `test_time_axis.py`.
- **The player's axis** runs left to right under the video and shows what is already transcribed and the place now; a press plays from there, a ★ from 8 seconds before it. The times under it are fewer when they would touch (`drawScale`). Test in `test_recording.py`.
- **Corners:** 12 px on what one presses or writes in (`--r-control`), 8 px on a small button in a row (`--r-small`), 0 on the axis (`--r-axis`). A strip of tabs is rounded at its four outer corners only. In the floating window only the question box changed.
- **Lecture summary** ("סיכום ההרצאה") on a saved lecture: only by a press, never by the light model, with a warning about the quota beside the button. Kept as `סיכום.txt` in the lecture's folder; a failed or cut one does not replace it. Tests in `test_ai_flow_ui.py`, `test_gemini.py`.
- **Asking again:** "נסו שוב" after an answer that failed or was cut. No automatic retry was added.
- **Answers inside Hevanti only:** the old window that connected AI apps is gone, with the copy buttons, `/api/mini_context` and the commands `open_ai_app`, `place_ai` and `external_ai`. When the quota is used up a subscription is offered (a Gemini key, for someone already on a subscription). Connections made in an earlier version keep working and can be turned off in Settings, Privacy (`#oldLinks`). The MCP prompt `exam` is removed.
- **YouTube:** the screen follows the session (`ytSess`), so a video after a blocked one opens as usual; the player is photographed only while all of it is in view. A question about the last seconds is told that they are not transcribed yet. Test in `test_youtube_page.py`.
- **YouTube, going on another day:** the place and the parts already transcribed (`.youtube.json`) were kept only once; Windows refuses to write over a hidden file, and the error was swallowed. Now a temporary file and a replace, and a failure goes to the error log. Test in `test_recording.py`.
- **YouTube, a held transcript:** a lecture watched before, whose transcript another program held while it was opened again, was read as empty, and stopping before anything played deleted its folder. Now a held file is tried again, and a lecture that could not be read is never deleted. Test in `test_live_loop.py`.
- **A recording, its progress held:** when another program held `.state.json` while a half-transcribed recording was opened, it was transcribed again over the old text. Now a held file is tried again, once more after the model is loaded, and what still cannot be read is renamed (`.state.old-*`, `.transcript.old-*`), never written over. A save that fails stays due and goes to the error log; the last one is tried 5 times. Tests in `test_recording.py`.
- **Sound kept for after the lecture:** one failure of the model (no memory for a moment), or a kept file that could not be read, deleted the sound and marked it as skipped. Now it is tried 3 times, as a transcript that cannot be written already was (`CATCHUP_TRIES`). Tests in `test_live_loop.py`.
- **Marks in a recording:** a marks file (`סימונים.json`) that was damaged, or that another program held for a moment, was read as empty, and the next mark was written over the ones from before. Now a held file is tried again (still held: the mark is refused and the file is not touched), and a damaged one is renamed (`.marks.old-*`). Two marks at once are both saved. Tests in `test_core.py`.
- **A downloaded recording two lectures share:** deleting one lecture deleted the recording when the other's `.state.json` was held by another program or damaged at that moment. Now a held file is tried again, and while a lecture's file cannot be read no downloaded recording is deleted (it stays on the disk, and the error log says so). Tests in `test_core.py`.
- **Moving a lecture with an open file:** moving or renaming a lecture while a file of it was open in another program failed, but left a full copy at the new place and the old folder with some of its files gone. Now the folder moves whole or stays whole (`move_folder`); a file held for a moment is waited for. The same when the course is changed during a live lecture, and when a lecture is deleted with no Recycle Bin. Tests in `test_core.py`.
- **A copy of the library, a held file:** a file that another program held was left out of the ZIP, one that broke off while it was read went in cut, and the message still said that all was saved (even with nothing in the ZIP, or after the disk filled on the way). Now a held file is tried again for about 2 seconds, a file goes in whole or not at all (`_zip_whole`), and the message says how many are missing. Tests in `test_core.py` and `test_core_ui.py`.
- **Closing the black window, a failure is logged:** when saving the lecture failed there, or Windows did not register the closing, nothing was written anywhere. Now the error log gets the type of the problem and its place in the code (`note_error`), with no name of a lecture. Tests in `test_core.py`.
- **Silent failures are logged:** 13 more places that went on without a word (the sound does not open or open again, the default speakers, a draft, the parts screenshots need, kept sound, a recording's link or download, a slide's text for a question, a syllabus file, the graphics card) leave one line in the error log: the type of the problem and its place in the code. Nothing else changes. Tests in `test_core.py` and `test_live_loop.py`.
- **A file or a text that is too big:** the server refused in the middle of the sending, Windows cut the connection, and the explanation ("up to 15MB") was lost: always for a big syllabus or question, about a third of the time for a text a little over 64KB. Now the answer goes at once and the rest is read and thrown away before closing (`_refuse_body`), also for a syllabus of a course that is gone. Tests in `test_hardening`.
- **Renaming a course with sound still to transcribe:** sound kept from a lecture of the course (a computer that fell behind) looked for the lecture under the old name, did not find it and was deleted, so that part of the transcript was lost. Now it follows the lecture, as when one lecture is renamed or moved (`kept_moved`). Test in `test_delete_privacy.py`.
- **Deleting pictures, one of them held:** a slide picture that another program held was not deleted, and the message counted only the others (or said there were none to delete). Now it is tried again for a moment (`PURGE_WAIT_S`), and what stays is said. Tests in `test_delete_privacy.py` and `test_readiness.py`.
- **A live lecture, its transcript held:** when another program held the transcript for about 3 seconds a line was lost, and after 5 the whole lecture stopped. Now the lecture goes on, the lines wait and are written in order once the file is free; what still cannot be written at the end is kept in a file beside the transcript.
- **Opening a recording from the library, its files held:** when another program held `.state.json` for a moment, the page said that the recording was no longer on the computer; when it was held (or the transcript was) while the list of lectures was read, the wrong answer was remembered and the play button was gone until Hevanti started again. Now opening tries again for a moment, and what could not be read is not remembered. Tests in `test_starting.py`.
- **A YouTube video, text lost or at a wrong time:** a piece of sound (10-18 seconds) had one place in the video, of the moment it began, so a jump, a pause or a change of speed inside it lost what came after it or wrote it at the wrong time. Now the sound is cut at those moments (`YtClock.breaks`, `video_parts`), and what was heard before, or another program's sound while the video is paused, is not transcribed at all. When a GPU catches up, short lines are no longer dropped as already heard. Tests in `test_youtube_live.py`.
- **A YouTube video, the first slide twice:** going back to the first seconds of a video saved its first slide again each time. Whether a part was already watched for slides also counted the 2 seconds before second 0, and the seconds before the first look were never marked as watched (`yt_look`). Test in `test_youtube_rect.py`.
- **A live lecture, the times after a break:** after breaks of 1-4 seconds in which no sound came, or a short beep in a long break, all the times that followed were early (they were counted from the length of the sound). Now they follow the clock (`sound_spans`). Test in `test_youtube_live.py`.
- **Opening a moment** (a search result, a mark) in a lecture with saved questions shows the transcript, not the questions tab.
- **A damaged progress file of one recording** (JSON, but not what Hevanti writes) raised an error that emptied the whole list of lectures. Now only that recording is shown without its player. A link that is not an address (`https://[x`) gets the usual message and not an error. Tests in `test_starting.py`.
- **Cloud copy** (for those who turned it on earlier): a write that failed because the file was held is tried again, and the "now" file is written when Hevanti closes and put right after a crash. Test in `test_course_ai.py`.
- **Wording:** the consent dialog, `PRIVACY.md` and `TERMS.md` say that slides also go to the subscription's company; one style for messages, guarded by `test_review_p2.py`.
- **Installer:** the policy, terms and license are formatted text (RTF, made by `tools/build_setup_dir.py`); the folder page names the 1.6GB of the model. Test in `test_release_files.py`.
- **Five small motions** (`DESIGN.md`, "Motion"): the start button of the quick-start window answers the press, an answer gets clear word by word (`freshen` in `ask.js`), the axis draws itself when a saved lecture opens (`timeAxis().draw`), a new ★ lands on the player's axis (`land`) and a new answer's bubble on the saved lecture's, and a first step that is done gets a check instead of its number (`stepState`). All off with both motion switches; the quick-start window now follows the app's own switch too. Tests in `test_motion.py`.

## 2.33 (17.12.2026)

- **Answers through the student's own subscription:** besides the free Gemini key, Hevanti can answer through Claude Code, Codex or Antigravity (`agy`) on the computer, with the student's own Claude / ChatGPT / Gemini plan (`CLI_APPS`, `cli_stream`, `cli_check`; settings `math.via`). No shell; every piece of text through stdin or Hevanti's own file; tools, commands, MCP servers and saved sessions off; the CLI runs in an empty folder of Hevanti's own. Not installed, not logged in, the plan's limit and a cut answer are said in Hebrew. Chosen on the first screen ("יש לי מנוי", only after a check that it answers) or in Settings, key tab. No terminal: "התקנה" runs winget with the company's package (`cli_install`), "התחברות" runs the CLI's own sign-in and waits for its status command (`cli_login`, `cli_signed_in`, `cli_job`), then the one-word check; programs installed a moment ago are found through the PATH saved in Windows and the installers' folders (`cli_search_path`). Three models for each, fast / balanced / advanced (`CLI_MODELS`, `cli_model`, settings `math.cli_model`; fast by default); a model the plan does not have is asked again with the CLI's own (`cli_answer_start`). Test: `test_cli.py` (a made-up CLI for each). The Gemini subscription (Antigravity) is in the code but not offered (`CLI_HIDDEN`): Antigravity has no way to turn its tools off, and it saves every conversation. Slides with formulas or handwriting are read through the subscription too (`cli_read`, the balanced model: Sonnet read a whiteboard in 4 s).
- **The installer downloads the Hebrew model** (`--download-models`, a task ticked by default, skipped in a silent install; 3 minutes with nothing arriving end it there, and Hevanti goes on when it opens). Test in `test_model_download.py`.
- **★ at once on the live screen** (`marks` in `/api/live`), and **a question after 15 minutes with nothing new** whether to stop the recording (`IDLE_ASK_S`, `idle_continue`).
- **Tutor:** small talk stays small talk, an unclear question gets one sentence asking to rephrase, a full follow-up uses the last answer. A live question goes to the light model after a busy or slow one. A picture with nothing clear in it is not sent (`shot_unclear`). A full stop after an inline formula stays on its line. The token log records what each question was.
- **Hover:** a button is coloured, never moved: outline buttons fill with the soft green (`--accent-soft`), solid ones brighten a little; no rise, no shadow. Test in `test_motion.py`.

## 2.32 (13.12.2026)

- **Dark title slides are kept:** a picture counts as empty (a locked or switched-off screen) only when at most 64 pixels are lit at full size, outside the grey of hidden windows (`empty_frame`, `EMPTY_LIT_PX`). The earlier rule (98% of a sample of every 8th pixel is black) threw away a dark title slide with one short word, which lights only 0.05-0.2% of the screen. Test in `test_core.py`, with real text at 24, 36 and 96 px.
- **No key, no copy buttons:** with no Gemini key the ask box (floating window and app) shows only one line and a button to the key in the settings; the buttons that copy a question to ChatGPT / Gemini / Claude show when the day's quota is used up, or when the student turned on another AI in the settings (off by default). Test in `test_core_ui.py`.
- **The Gemini key is a must:** the "I have a paid ChatGPT / Claude / Gemini subscription" way without a key is gone (the home page's first state, the settings and the one-time question in the ask box). A settings file with the old `"plan": "paid"` and no key is treated as no key, and the old value is dropped at the next change. While there is no key, every launch of Hevanti that opens the app window shows a dialog once (`#keyNag`, `key_nag_wanted`, `key_nag_seen`) with a button to the key in the settings; "אחר כך" or Escape closes it until the next launch. The copy-to-ChatGPT/Gemini/Claude buttons when the quota is used up, and the connection of AI apps (MCP), stay. Tests in `test_home_modes.py`, `test_quota.py`, `test_core_ui.py`.
- **Live lecture screen:** the transcript takes the whole width by default. The button "שאלה ל‑AI וצילום מסך" (at the end of the transcript's search row) opens the side panel with the question box, the last screenshot and what is photographed, and closes it again ("הסתרת השאלה והצילום"; `aria-expanded`). The choice is saved in the settings (`live_panel`, `/api/cmd` and `/api/app`), not in the browser, so the next lecture opens the same way in any window. Closed, that button is the one solid green of the screen; open, it is a ghost and "תשובה כאן" is. With the panel closed, paused screenshots are said in a line above the transcript, with "▶ המשך הצילום". The YouTube screen keeps its layout (the player and the question box in one column). Test: `test_live_panel.py`.

From the laptop test of 12.12.2026 (a laptop with no graphics card):

- **Lag warning:** said only after the transcript stayed over `LAG_WARN_S` for `LAG_WARN_HOLD_S` (a minute), not on one jump that is gone within seconds; NVIDIA and `install_gpu` are named only when the computer has an NVIDIA card (`lag_warning`). Tests in `test_core.py`, `test_live_loop.py`.
- **Muted speakers:** the speakers muted or at 0% in Windows (`DefaultSpeakers.silenced`, `IAudioEndpointVolume`) for `SILENCED_WARN_S` are said in the floating window (`info.sound_warn`, `#sndWarn`) and the black window. Test: `test_mini_sound.py`.
- **Very quiet sound in the windows (13.12.2026):** the quiet-sound warning, until now only in the black window, is also a caution line in the floating window (`#quietWarn`) and, with the muted one, above the transcript on the live lecture screen (`#liveSnd`). It shows after `QUIET_WARN_S` of quiet sound, stays through pauses and goes when a piece comes at a normal volume (`quiet_sound_shown`, `info.quiet_warn`, `QUIET_NOTICE`); its X (`quiet_dismiss`) hides it until the end of the lecture. Muted speakers win when both are true. Tests in `test_core.py`, `test_mini_sound.py`.
- **Slides:** a picture that is all black (a locked screen) or mostly the grey of hidden AI windows is not saved nor sent (`empty_frame`). Google AI Studio is painted grey like the other AI sites. The question's picture is told to Gemini as a screenshot Hevanti took, so the answer no longer says "the picture you uploaded" (`IMAGE_NOTE`).
- **Second launch:** starting Hevanti again while it runs asks the running copy (`relaunch`) to bring its open window forward (the app, or the quick-start window); it opens one only when none is open.
- **Small fixes:** the pages are marked `notranslate` (Chrome offered to translate them); the agreement before recording is read from the settings too, so another browser does not ask again; the report names the processor (`cpu_name`) and both browsers; the "⋯" menu's "התחלת הרצאה חדשה" has the start icon, not the stop square.
- **★ in time order:** a mark waits (`pending_marks`, `flush_marks`) until the line of what was said before it is written, at most `MARK_HOLD_S` (90 s), so the file and the window list it after that line, not above it. Test in `test_live_loop.py`.
- **A recording that was left:** once its player is left (or it transcribes in the background) it is not "running", so home lists it at once in the green card; leaving bumps `lib_rev`. Test in `test_core.py`.
- **Home step 2** is marked done as soon as the Hebrew model is there, also before the key step. Test in `test_home_modes.py`.
- **A stopped model download** says where it stopped ("ההורדה נעצרה ב-8%") at home and in the settings (`partial_download_pct`, `models.he.partial`). Test in `test_core.py`.
- **Closing with X:** a small helper started with Hevanti (`start_close_watch`) waits for the process to end, however it ends, and then closes the floating window's and the quick-start window's browsers. Test in `test_core.py` (Windows).
- `docs/real-lecture-test.md`: which part of the green card to press, and where the times of an answer are.

## 2.31 (10.12.2026)

- **Recordings:** the home page's "continue" card opens a recording with no marks straight in the player, at the minute it was left. A recording whose player has not reported for `PLAYER_SILENT_S` (90 s: it never loaded, or its window was killed with no `pagehide`) counts as left and closes, as a normal leave does. The quick-start window says when starting a lecture will stop a recording transcribing in the background (`#bgRun`). A Panopto link with no name is offered as "הקלטה מפנופטו" with its site (`offerName`). Tests in `test_home_modes.py`, `test_recording.py`, `test_core_ui.py`.
- **YouTube:** a page with a YouTube video inside is refused with a message that says to paste the YouTube link here (it opens in the official player) and gives the link yt-dlp found (`YOUTUBE_MSG`, `site_download`). Test in `test_review_p1.py`.
- **Answers:** a formula on a line of its own (a fraction) no longer shows a vertical scrollbar beside it; its box had a few px of phantom height, so the wheel scrolled the exponent out of view (`overflow-y:hidden` on `.mx.d` in `ask.js` and `app.html`). Test in `test_core_ui.py`.
- **Floating button:** opaque at rest (alpha 255, was 235) with a soft two-layer black shadow, drawn in its own click-through layered window (`HevantiMiniButtonShadow`, `_button_shadow`) so clicks round the circle still reach the lecture. The recording dot moved to the bottom corner on the screen-edge side, 11 px with a 1.6 px ring (was 14 px at the top, where it read as an unread badge). Tests in `test_core.py`; a contrast pair for the dot and its ring in `test_contrast.py`.

## 2.30 (8.12.2026)

- **No internet mid-lecture:** a formula slide that could not be read for lack of internet is kept and read once the connection is back (`MATH_NET_RETRY_S`); clearer "no internet" and Wi-Fi login messages. Test: `test_offline_lecture.py`.
- **Smoother windows:** the floating window closes with an even ease and gives the keyboard back; the quick-start window closes only once the app window is up; home shows whole once its state is known.
- **CI:** `installer-smoke` keeps the built installer as an artifact for 14 days.
- **Demo video, new ending:** `teaser.mp4` (app and `site/assets/`) no longer shows the saved-lecture home state that was removed on 30.11.2026. From 0:25 it shows the home card "להמשיך מאיפה שעצרת", the "הסימונים שלי" tab, and a mark opened in the transcript; 0:00-0:25, the captions and the poster are unchanged. Filmed on a test copy; no frame shows a version number.
- **Smooth screen capture:** slides are photographed with DXGI Desktop Duplication (`SmoothGrab`, pure ctypes, no new package) instead of mss's GDI BitBlt, which stopped Windows from drawing for ~25 ms at every look: a video on the screen skipped 3-4 frames every 3 s (measured 8.12.2026 at 144 Hz: 23-24 long gaps in 20 pictures with mss, 3-4 with Desktop Duplication, the same as with no capture; a picture takes 5 ms instead of 23). An area across two screens, a rotated or HDR screen, or a screen on another graphics card than the one Windows lets us use, goes to mss for that picture; three failures in a row switch to mss for the lecture and say so once. `LT_SMOOTH_CAPTURE=0` turns it off. Test: `test_smooth_capture.py`.

## 2.29 (7.12.2026)

- **Model download on a weak line:** a cut piece goes on from the byte it reached (also after a restart), a network drop is waited out instead of switching to the slow regular download from zero, small files are tried again too, and the download tries again by itself when the internet comes back ("אין חיבור לאינטרנט" on the page, "try again" only after an hour with nothing arriving).
- **Reading the slides (Tesseract):** settings, tab "צילום וטשטוש", say whether it works and install it with one click (`install_ocr`, `ocr_public`); a failure in the hidden install of Hevanti-Setup was seen nowhere. `install_ocr.ps1` tries each download 3 times.
- **A network that wants a login, or blocks the model:** a certificate error (a Wi-Fi login page) says to open a browser and log in; after an hour with nothing it suggests another network (a phone hotspot). The quick draft's files are checked by SHA-256 (`ZIP_SHA`).
- **Model download, more:** the free room is checked first (a Hebrew sentence with how many GB to free, nothing written); the regular download runs in a process of its own, so "start again" and quitting really stop it (no two downloads side by side); the GPU libraries install goes on from a cut file (`--resume-retries`) and has 4 hours instead of 30 minutes.
- **Stopping on a laptop with no graphics card:** the last seconds Whisper has no time for are written from the quick draft, marked "[טיוטה מהירה]", instead of being skipped (`tail_draft_line`).
- **A recording link from the browser (`/send`):** at most one offer per `LINK_GAP_S` (15 s), and the offer's focus is on "ביטול", so Enter does not accept what another site sent. The site's name is isolated (it read reversed).
- **One name:** "התחלת הרצאה" in the home page, the floating window and the quick-start window (was also "התחל הרצאה" and "התחל תמלול").
- **The floating window:** a sound-wave icon instead of a microphone (Hevanti never uses the microphone).
- **No study cards:** the saved lecture no longer has the summary / mock exam / formula sheet cards (a whole-lecture task spent most of the free quota, and the light model made mistakes in it). One line says these are made in the student's own AI app through the connection. The tab is now "ההרצאה"; "הסבר לכל הרגעים" stays in the marks tab.
- **Whole-lecture tasks** ("הסבר לכל הרגעים") try the full flash models first and the light one only after them (`task_model_order`); a live question keeps the fastest first.
- **The Hebrew model in the settings:** tab "מתקדם" shows its state and a download button, for a student who pressed "דלגו" in the first-run step.
- **A very long course name** in the recording box no longer widens the page on a narrow window.
- **The black window's stop lines** ("עצירה: ... (N שניות מתחילת הסיום)") count from the stop press; they always said 0 (`stop_clock_start`).
- **Titles:** a lecture the student numbered ("הרצאה 3") is not shown as "הרצאה 4: הרצאה 3".
- **An answer cut by a busy Google** (an error 500/503 inside the stream, after the first words): the same question once more on the next model; the page replaces the cut answer (`_ask_again`, markers `ASK_RETRYING` / `ASK_RESTART`). The "⚠" line is always right to left, also when it starts with "Gemini".
- **Review of 6.12 (after PR 117):** a cut whole-lecture task retries on a full flash model too (`_ask_again` uses `task_model_order`); a second model that gives no words keeps the cut answer; a second `/send` link within `LINK_GAP_S` replaces the offer quietly instead of being dropped under "sent"; the stop draft is written in 8-12 s lines, newest first, within `TAIL_DRAFT_BUDGET_S`; the saved lecture opens with the free question open; "optional" in Settings > Advanced moved below the Hebrew model; "פתיחת האפליקציה" in the quick-start window; `README.txt` no longer promises the removed study cards.
- **Design and accessibility round (7.12):** one row for a mark on the course page and in the marks tab (★, time, what was said with its formulas drawn, actions on the side; "חשוב" no longer sticks to the time), one solid green per tab; the sentence about old "?" marks only when there are any; the in-app guide in folding parts; the "now choose an AI" message keeps Latin names whole and no longer covers "סגירת האפליקציה" on a phone-width window; the floating window's answer opens with its gist in bold and "על מה זה מבוסס?" is a clear button; radii and sizes of the floating window follow `DESIGN.md`; course names with English are isolated (`<bdi>`), English phrases carry `lang="en"`, tabs carry `aria-controls`; the big picture has a close button and keeps the focus; "לעצור ולמחוק" / "לעצור ולשמור"; in a saved lecture the times in answers are chips that open the transcript and "###" headings are bold; the video shows its length (0:40) before it plays.
- **A ★ pressed while the model loads** (the first ~25 s) is kept and written at its own time when the transcript starts (it was refused and lost). The shortcuts are registered from the start of the lecture, so Ctrl+Alt+M works then too, and Ctrl+Alt+P pressed then is not undone.
- **A live answer cut by a busy Google:** the next model has 8 s to start (`GEMINI_LIVE_RETRY_S`), not the whole 15 s start limit on top of the 25 s total.
- **The quiet-sound warning** measures the loudest half-seconds of a piece (`loud_level`), not its average, with `QUIET_RMS` 0.0015: a lecture's pauses made it show at an ordinary volume. An estimate, not measured on a real lecture (the checklist has a step).
- **Release notes:** the installer's SHA-256 line was split over three lines (PowerShell joined a list of lines); fixed in `release.yml` for the next release.
- Smaller: the key box placeholder reads right to left, "ל-Gemini" never breaks after the hyphen, "יצירת הקובץ" no longer breaks at 320 px, the formula format moved out of the task text the student sees, one key pattern for the log and the report, the update link falls back to the releases page.

## 2.28 (30.11.2026)

- **Home:** the same with or without a lecture. While one is recorded, a ghost button "למסך ההרצאה" replaces the two start buttons; a lecture that was just saved no longer changes home.
- **Live screen opened directly** reads the course list, so it shows the course. The language question of a recording from the Panopto bookmark has one solid-green button.
- **Model download (found on a laptop with no GPU):** after "skip" the top bar no longer says it is ready while the Hebrew model is missing, failed or coming down (no warning when only the English model is needed). The line under the bar never goes back to "starting" while a percent is known. The fast download retries its first call and says in plain Hebrew when it falls back to the regular one, which now shows its MB. A stuck download can be started again. Quitting in the middle of a download ends the process at once, and the next run goes on from the same file.
- **Stopping a live lecture:** at most 8 seconds (was 20) are spent transcribing what still waits; a piece that cannot end in time does not start, and the skip is written in the transcript.
- **Recording download in pieces (HLS):** MB only, no percent or minutes from a guessed size.
- Reasons the quick-start window did not open are in Hebrew in the black window.

## 2.27 (30.11.2026)

- **First run:** the Hebrew model and the NVIDIA card are steps on the home page; no quick-start window before the model is there. The NVIDIA notice is one low strip with an X (this run only).
- **Floating button:** it can no longer be turned off (the setting is gone; an old `mini_button=false` is ignored).
- **Recorded lectures:** the floating window shows the recording's name and offers the course read from the first slide; taking it moves the recording's folder when it is closed.
- **Recording screen:** a closable notice at the top says to ask through the floating button, a hint replaces the ask box, the transcript column is narrower.
- **Panopto bookmark:** `/send` offers a recording link without the run's secret (nothing starts without the student).
- **Fix, long lectures:** window icons were loaded again every few seconds and never freed, until Windows' limit of 10,000 graphic objects per
  program was reached: then the floating button and the "★ סומן" message crashed and no slides were saved. Each icon is now loaded once, a window is
  touched only when it lost our icon, drawing checks and frees its objects, and a screenshot failure keeps its whole traceback in the log.
- **Fix, quick draft on a slow line:** the small model of the quick draft (70 MB) is now downloaded in pieces that go on from what arrived,
  with three tries (20 s and 60 s apart, also in the middle of a lecture). Each failure is said in the black window and on the page, and says
  that the transcript goes on. Before, one timeout ended it silently for the whole lecture.

## 2.26 (29.11.2026)

- **Floating window, "start a lecture" with nothing running:** if the quick-start window is already open but minimized, it comes back to the front (it stayed on the taskbar).
- **Floating button:** it no longer turns to an X for a moment when Hevanti opens (the small window waiting off the screen was mistaken for an open one while it was being made).
- **Quick-start window:** choosing "live in English" no longer makes the window scroll (the bold label wrapped into two lines); the three kind buttons stay one line and the window is 30 px taller.
- **Floating window, before the first question:** in an ordinary window the picture and the line "or press one of these questions" are no longer hidden; a short window makes them smaller instead, and only a very short one scrolls.

## 2.25 (29.11.2026)

- **Demo video, 40 s:** `teaser.mp4` in the app and on the site (`site/assets/`) now ends with the saved lecture: the home page lists
  the marks, and one opens in the transcript a moment before, on its yellow line. 35 s → 40 s, 1920x1080, no audio, 5.5 MB. The first 25 s and the
  poster are the same; no frame shows a version number.
- **Answers, formulas:** a `---` line is a thin divider, **bold** that holds a formula is bold with no stars shown, and a Hebrew line that
  starts with a formula is laid out right to left (its closing bracket stays in place).
- **Answers:** a long line wraps instead of making the answers area scroll sideways, and a source time chip goes after the full stop of its sentence, not before it.
- **Floating window, short window:** before the first question the example questions no longer run over the question box when the window is
  short or the text is large. The empty state now shrinks with the free height (a size container on `.convwrap`: the question mark goes first,
  then the small line, then the second example) and scrolls as a last resort (`min-height: 0`, `justify-content: safe center`). A test in
  `tools/test_mini_send.py` checks five window heights and fails without the change.

## 2.24 (26.11.2026)

- **The end of what was said is written when the sound stops:** when the speakers go completely idle (a paused video, a lecturer who stopped
  while Zoom sends nothing) the loopback delivers no audio at all, so the last, half-filled piece waited for the next sound: in a real English
  lecture the final sentence came a minute late, with a false "late by 60 seconds" and "close heavy programs" warning. After
  `IDLE_FLUSH_S` (4 s, `LT_IDLE_FLUSH_S` for tests) with no sound at all, the waiting piece is transcribed. `tools/test_live_loop.py` has a
  test that fails without the change. `tools/bench_transcribe.py` now wraps PyAV's `av.open` before decoding, like the app.

## 2.23 (26.11.2026)

- **Also in 2.23:** a long course name no longer pushes the ★ and menu to a second row; the "new conversation" link under the box is gone (it is in the ⋯ menu); one name, "the floating window", everywhere; a lecture starts only when its transcription model is on the computer (the quick-start window offers the download and shows its progress); home: the marks button is its own button, "all courses" is a pill, hover and focus states; the settings tip stays closed after the X; closing the black window stops the floating and quick-start windows too; the installer is in Hebrew regardless of the Windows language; uninstall leaves other programs' folders alone.

- **New demo video:** `System/Program/media/teaser.mp4` and `site/assets/teaser.mp4` (with their posters) were filmed again on a test copy
  with the new floating window: the round button over a full-screen lecture, a question and its answer, "what did I miss" for 7 minutes,
  a ★ and the lecture page with the mark. 35 s, 1920x1080 (was 1280x720), no audio, captions, 4.5 MB. The lecturer's face is blurred.
- **Cut answers are said to be cut:** a Gemini stream that ends with words but no `finishReason` (Gemini closes every whole answer with
  one; its streams give no size, so the old "shorter than promised" check never fired) now shows "⚠ התשובה נקטעה" and is not saved to
  "שאלות ותשובות.md" or counted as a good answer in `tokens.jsonl`. Google's `error` event inside a stream is no longer skipped: before
  the first word it is said like the same HTTP error (`_gemini_error`), after it "Gemini stopped in the middle". Seen in a real run on
  25.11.2026 (33 tokens, cut in the middle of a word). Tests in `test_gemini.py`; the fake streams in other tests now end with STOP.
- **Share image (WhatsApp, link previews):** `site/assets/og-share.png` (1200x630, 122 KB) says "a floating window over the lecture" like the page title, with the floating window and an answer. It has a new file name so apps that cached the old picture fetch the new one; the old `og.png` is gone.
- **Floating window answers:** a question typed in English keeps its question mark at the end (`dir="auto"` on the question bubble); the
  times in an answer are small pills with a drawn clock instead of an emoji and a monospace run (soft green and clickable when the page can
  open the transcript there, an outlined grey chip when it cannot); the conversation sits just above the question box (`align-content: safe end`).
- **Landing page (`site/index.html`):** the title is "a floating window over the lecture"; the video comes first; three setup steps and the
  "Windows protected your PC" note sit under the download button; the demo window invites a click; a download bar for phones with "copy
  the link for my computer"; repeated icon cards became ruled rows; no eyebrow labels; neutral shadows; selection and scrollbar colours.
  It goes to Netlify by hand, separately.
- **Longer pieces on the CPU:** with no graphics card, a Hebrew live lecture with the quick draft is written in 20-28 s pieces instead of
  10-18 s (`CPU_MIN_CHUNK_S` / `CPU_MAX_CHUNK_S`, `LT_CPU_MIN_CHUNK_S` / `LT_CPU_MAX_CHUNK_S` for tests; never over Whisper's 30 s window).
  Measured on an i5-1235U with `tools/bench_chunks.py`: 0.82 vs 0.50 seconds of work per second of lecture, the same words. Without the
  quick draft (still loading, or it failed), English and YouTube, the short pieces stay; a graphics card is untouched.
- **"Running late" on the CPU** shows only when the lag passes the longest piece plus 5 s (`/api/live` carries `lag_show`); a graphics card
  keeps 10 s. The note to the AI about seconds not yet transcribed now counts the sound still waiting in the queue.

## 2.22 (19.11.2026)

- **Home by state:** the home page shows what matters now, in one of four states with one solid-green action each: the first time
  (connect the answers, then a first lecture; replaces the "let's start" popup), a lecture running (time, the last three lines, the
  marks so far, the last slide, floating window, ★, stop), a lecture just saved (its marks, each opening 8 s before), and a regular day
  (continue where you stopped, my courses, the last three lectures). Home never starts a lecture: every "start a lecture" opens the
  quick-start window. At most one bar shows above the state.
- **Floating window redesign:** the title row is the course (with the recording dot), a yellow ★ and a "⋯" button at the left corner that opens a
  menu: new conversation (only while the box holds one; it clears it), to the app, stop recording (with no lecture: start a new lecture) and close Hevanti (stop and close still ask twice). "Answer here" takes
  the full width of its row; the "behind by N seconds" pill (with a clock) sits at its left and explains itself when pointed at. The menu
  works with the keyboard (Enter/Space, arrows, Esc). "To the app" shows the app on the lecture screen (live, YouTube, or the recording's
  player), using the open app window if there is one.
- **Small fixes:** the white "go through the marks" button (now a button of its own: it opens the lecture's marks list, the card opens the first mark) on the home page's green card shows only when the lecture has marks, at its
  own width; "start a lecture" at home minimizes the app only after the quick-start window has drawn its page, so there is no blank
  moment between them.
- **"Open the app" in the quick-start window:** with the app already open (for example minimized after "start a lecture" at home) it
  brings that window back instead of opening another one each time.
- **"Paste a key" in the floating window:** with the app already open, the open window goes to the settings (and comes back from the
  taskbar if minimized) instead of a second app window opening.
- **YouTube slides:** saved again. Since each screen of the app has its own window title ("<screen> · הבנתי"), the player's window
  was not found and no slide was saved; found on a real Windows run.
- **Floating window and quick start:** stopping from the
  floating window (two presses) with a "saved" card; the round button stays while Hevanti runs; opens smoothly the first time and
  follows light/dark at once; the opacity slider is the right way round.
- **After the lecture:** a "questions and answers" tab per lecture; every ★ is a question that was put off, with one button to explain
  the moment; under each answer, a closed "what is this based on" row that opens and closes on a click (the slide that was sent and the transcript lines).
- **Answers:** a very short answer first, "more detail" or "give an example" to widen it; the whole lecture text is cut with a notice
  when it is too long for one question (the last part for a question, the first for a whole-lecture task); an empty answer goes on
  to the next model; a network that interferes with the secure connection is named instead of "no internet".
- **Screens:** with more than one screen the lecture's screen is found from the windows in view, and one-window mode finds its window
  on any screen.
- **Security and data:** the pages are given only to a browser that came from Hevanti (a secret per run); models live in the user's
  own folder and are pinned by SHA-256; a damaged settings file is restored from the last good copy (and the student is told, also when
  the key is gone); uploads never overwrite another recording; a failed rename keeps the lecture; one-click backup of the library.
- **Accessibility:** text size, reading spacing and contrast reach the small windows; no text under 14 px; a screen reader says which
  transcript line is marked.
- **Logo:** the letter ה in the speech bubble; yellow only for ★.
- Many fixes from two independent reviews (see `System/VERSION.txt`).

## 2.20 / 2.21

- Quick-start window, the redesigned round button with a red recording dot, stopping from the floating window, a course guessed
  from the first slide, "send by e-mail" in the problem report, one solid green action per screen.

## 2.19

- ★ is the only mark (the old "?" is still read); the highlighter band on the marked line; the "what I missed" buttons (3, 7, 15 minutes);
  the problem report; the GPU capsule; calmer colours and spacing.

## 2.18

- Settings and the key are saved whole or not at all, and a key that cannot be encrypted is not saved; clearer Gemini errors; a live
  question tries at most two models and gives up in about 25 seconds; the delay of the transcript is shown.
