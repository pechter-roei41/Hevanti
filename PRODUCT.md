# Product

## Platform

web

(Windows desktop app; the UI is a local page served on 127.0.0.1 and opened in the browser. Hebrew, right-to-left first; English also supported.)

**Scope, today:** only online lectures (Zoom and the like, YouTube) and recordings, played on a Windows computer. Hevanti captures what the computer plays (WASAPI loopback), never the microphone, so an in-person lecture in a classroom is out of scope; there is no phone, tablet or Mac version. The site, the README, the first home screen and the in-app guide say so in plain words.

## Users

Israeli university students, mostly on an ordinary laptop (no discrete GPU assumed). They use Hevanti during a lecture (live, Zoom, recorded or YouTube) or after it, to ask questions about what was just said and to mark moments they did not understand.

## Product Purpose

Hevanti (הבנתי) is a lecture companion. It transcribes lectures on the student's computer in Hebrew or English and saves a picture of every new slide or board. Two things sit at the core:

- **The floating window** (Ctrl+Alt+Q), always on top, also over a full-screen lecture: type a question (Enter or a small round arrow inside the box; the box grows to four lines) and get an answer based on the last minutes of the lecture and the slide on screen (a course question the lecture did not cover is answered from general knowledge, and says so), in a conversation area that takes all the free height. "More details" and "give an example" stay in view at the bottom of the last answer; before the first question two example questions are offered. The window is 80% solid by default (a slider in the settings). It has three "what did I miss" buttons (3, 7, 15 minutes), and answers cite the time of the transcript line they rely on (a link only when the page can open that line).
- **One-click marks** (★ only, since 2.13; Ctrl+Alt+M; in a live lecture, a recording or a YouTube lecture) that mark the moment without stopping to listen, then list every mark with what was said just before it. In a transcript the line said just before the mark carries a highlighter band, a ★ and the words "מסומנת" for a screen reader. "?" marks from older lectures are still read and shown, with the same band.

Around them:

- The floating button: a green circle with the logo as a thin line and a red recording dot (a play sign instead while a recording is open in the player); a click opens the floating window, which grows out of it while the logo turns into an X that closes it; no motion when the student asks for none.
- The floating window's "⋯" menu holds "new conversation" (only while the box has one), "to the app" (shows the app on the lecture's screen, in the window that is already open if there is one), "stop recording" (two presses; with no lecture it starts a new one) and "close Hevanti" (two presses). A stopped lecture says it was saved, with a link to open it; when the window is closed the same message shows above the round button.
- A quick-start window in the middle of the screen when Hevanti opens: the course (guessed from a window title or the weekly schedule, never silently) and the kind of lecture, then "start" runs the transcript in the background; the home screen stays one click away and is what a first start (its "let's start" state), a missing key, a Hebrew model that is not on the computer yet or a GPU problem shows.
- A home screen by state, one solid-green action in each: the first time (steps one after another: connect the answers, download the Hebrew model on a press with a progress bar (a fast download that fails is tried again, then falls back to the regular one, and says so; a stuck one can be started again), the NVIDIA install when there is a card Hevanti cannot use yet, then a first lecture; the model and the card can be skipped for this run only, nothing is saved, so the next start offers them again; the English model is never part of it and downloads only when an English lecture is started), a lecture running (what was said now, the marks so far, the last slide, the floating window), a lecture just saved (its marks), and a regular day (continue where you stopped, my courses, recent lectures). The quick-start window is the only way to start a lecture; home never starts one.
- The live lecture screen in the app is the transcript, the whole width, by default; one button ("שאלה ל‑AI וצילום מסך") opens a side panel with the question box and the last screenshot, and closes it again. The choice is saved in the settings and kept for the next lecture (decided 12.12.2026: on a laptop the transcript is what the student reads there; questions during the lecture go to the floating window). The YouTube screen keeps its own layout: the player and the question box in one column, the transcript beside it.
- A lecture that started with no course offers the course named on its first slide (local OCR; offered, never applied by itself), and the course of a recording lecture can be changed at any moment: the lecture moves there when it is saved. A recorded lecture (with video) gets the same offer and moves when it is closed; with no course, the floating window shows its name.

Success is measured by study time saved, number of users, and being a project worth showing.

## Positioning

Open source (MIT), with no Hevanti server and no model of its own. The AI inside Hevanti is Google's Gemini, called with the student's own free API key (Google AI Studio): when the student asks, Hevanti sends the question, the last minutes of the transcript and the current slide to Gemini and shows the answer under the question; it also reads formulas and handwriting on slides through Gemini. The key is stored encrypted on the student's computer. Since 2.33 the student can instead answer through a Claude or ChatGPT subscription they already have: Hevanti runs the company's own command-line program on the computer (Claude Code or Codex) with its tools turned off; the answer then counts against the student's own plan, not a Gemini quota. Transcripts and slides otherwise stay on the student's computer. Without a key, the question plus the last five minutes can be copied to ChatGPT, Gemini or Claude. A small MCP server lets the student's own AI app read the lecture directly.

## Operating Context

During a live lecture the student is listening, so interactions must be quick and non-disruptive. After a lecture: the transcript, a summary at one press, a free question, explanation of marked moments; a mock exam or formula sheet is made in the student's own AI app through the connection. (The study cards were removed on 6.12.2026: a whole-lecture task spent most of the free quota. The summary came back on 24.12.2026 as one button: never automatic, never by the light model, with a warning beside it that the free quota can run out.) A saved lecture is drawn as a time axis (slides, marks, questions) that opens any moment, and home shows the last one and the last week of lectures. Lectures live in a folder per course in "הקורסים שלי"; each course has a page with lectures, marks, syllabus and glossary (glossary terms improve transcription). Also: search across everything said, recorded lectures in a player synced with the transcript, optional cloud sync to the student's own Google Drive or OneDrive, and a one-click backup of the whole library to a ZIP file.

## Capabilities and Constraints

- Must work on an average student laptop; no local AI model by default.
- Transcription runs on the CPU by default and is much faster and keeps pace with long lectures on an NVIDIA graphics card. Hevanti detects the card at start-up; when it is there but unused, the home page offers a one-click install of the NVIDIA libraries (about 1 GB, once) and a restart, as one low strip under the lecture buttons with a close X (closed for this run only, nothing is saved), and on every other page a capsule in the top bar offers the same install (never both at once; with no card, or a card in use, there is no capsule and no device pill). Anyone with an NVIDIA card should be steered to it. There is no "is my computer good enough" checklist: the guide only recommends the card.
- The built-in AI is Gemini through the student's own API key (stored encrypted via Windows DPAPI; a key that cannot be encrypted is not saved), or the student's own Claude or ChatGPT subscription through its command-line program: a key, or (since 16.12.2026) a connected subscription through its own command-line program, is a must: without one of them there is no "answer here", so the interface makes that state and its fix obvious (the home page's first state, and a reminder dialog once in every launch while there is no key). When the free quota runs out: reduce usage and show a clear message.
- Settings and the key are saved whole or not at all; a damaged settings file is kept and the last good copy is used, never read as "no settings" quietly.
- A live question tries at most two Gemini models (and the light one once more when the quota stopped them, with at most 8 seconds spent finding which models answer) and gives up within about 25 seconds; an answer that Gemini blocks or cuts shows why.
- Transcription that falls far behind is protected: the floating window shows the delay in seconds (over 10 with a graphics card; with none, more than a whole piece of 20-28 seconds and a few seconds, since pieces are longer there), and sound that waited more than about five minutes is set aside, so the transcript goes on from now: it is kept on the computer and transcribed after the lecture, into the transcript at its own times (Roei's choice, 17.12.2026: nothing the lecturer said is lost, at the cost of the full transcript coming some minutes after the lecture). With no room on the disk it is skipped and said.
- One app window: "paste a key" and "to the app" in the floating window and "open the app" in the quick-start window show the window that is already open (restored from the taskbar if minimized) instead of opening another one.
- Nothing leaves the computer without the student's consent: questions, summaries and exports only when asked; with a saved key, pictures of slides with formulas or handwriting go to Gemini by themselves (with a connected subscription instead, through its command-line program) (on by default, can be turned off, written in PRIVACY.md); the model and update checks send no lecture content; cloud sync is off until turned on; the app listens only on 127.0.0.1.
- Only computer audio is captured, not the microphone.
- YouTube plays in YouTube's own player, never downloaded.
- Formulas are rendered with KaTeX.
- "Report a problem" shows the details to copy and the student sends them herself, in a GitHub issue or by e-mail (a mail window opens; Hevanti sends nothing).

## Brand Commitments

Name הבנתי / Hevanti and its logo: one mark everywhere (green speech bubble with a short tail and the Hebrew letter ה in white; drawn the same in the app and player headers, favicon, floating button, installer icon and video). No second small-size variant. Hebrew first: interface and guide in Hebrew, GitHub README in English. App fonts are Secular One and Assistant (existing assets).

## Evidence on Hand

Real code, tests (`tools/test_*.py`), a 40-second how-to video (`System/Program/media/teaser.mp4`, footage of the interface), a release, the in-app guide ("איך משתמשים"). No proof of a large user base yet (the code-signing application was declined for lack of it); do not fabricate user counts or testimonials.

## Product Principles

1. The student is listening: every in-lecture interaction must cost seconds and no attention.
2. Privacy by default: local first, no server, consent before anything is sent.
3. Hebrew and right-to-left are the primary experience, not a translation.
4. Works on the average student's laptop and free tools.
5. The AI is the student's own: Gemini through their own key, or (since 2.33) their own Claude or ChatGPT subscription through the company's command-line program on their computer. Hevanti holds no model, no server and no key of its own.

## Accessibility & Inclusion

Existing features to preserve: adjustable text and interface size, reading spacing, high contrast, no-motion mode, screen-reader announcements, keyboard-friendly floating window; the recording player follows the same display settings; tabs move with the arrow keys; every screen has a main heading and a page title.
