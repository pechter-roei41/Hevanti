# Hevanti (הבנתי)

**Ask during the lecture, mark the moments that matter.** An open-source lecture companion for students on Windows.

[![Downloads](https://img.shields.io/github/downloads/pechter-roei41/hevanti/total?label=downloads)](https://github.com/pechter-roei41/hevanti/releases)

Website and download page: https://hevanti-app.netlify.app

> Hevanti is still being tested, and things may change or break. If something does not work, use "Report a problem" at the bottom of the home screen (it shows the details to copy; you send them in a GitHub issue or by e-mail to hevanti.support@gmail.com, Hevanti sends nothing by itself), or open an [issue](https://github.com/pechter-roei41/hevanti/issues)).

Hevanti writes down everything said in the lecture, in Hebrew or English, while it runs on your computer. Its core is two things:

- **The floating window.** A small button with the Hevanti logo sits at the edge of the screen (or press Ctrl+Alt+Q). It opens a small always-on-top window, also over a full-screen lecture. Its title row is the course (with a recording dot), a yellow ★ and a "⋯" menu. Type a question (the box grows up to four lines; Enter sends, Shift+Enter is a new line) and press Enter or the small round arrow inside the box, and the answer is written under it, in an area that takes all the height that is left, with "more details" and "give an example" always in view at the bottom of it (before the first question the area offers two example questions to press; a hairline, a soft fade and a thin scroll bar set it apart), based on what the lecturer said in the last minutes and the slide on the screen. Three "what did I miss" buttons (3, 7 or 15 minutes) ask for a summary of the last minutes in one click, and an answer shows the time of the transcript line it relies on as a small clock chip (00:20:44; in a saved lecture or the player a click jumps there). Formulas are drawn with KaTeX. With no lecture running the title row says "אין הרצאה פעילה" (grey dot, the ★ off), a quiet note fills the middle, and at the bottom are a solid green "start a lecture" button (it opens the quick-start window; if that is already open, nothing happens except that the floating window shrinks back into the round button) and, when there is one, "go over the last lecture" (a recording, a video or a live lecture), which opens it in the app.
- **The floating button:** a solid green circle with the logo as a thin line and a small red dot while a lecture is recorded. A click opens the floating window, which grows out of the circle (above it, or below it at a top corner); the logo turns into an X, and a click on the X closes the window back into the button. "No animations and motion" in the accessibility settings (or Windows without animations) turns the growing and the turning off.
- **The "⋯" menu, stop and saved:** the floating window's menu has "new conversation" (only while there is one in the box), "to the app" (hides the floating window and shows the app on the lecture's screen, using the app window that is already open; the lecture goes on), "stop recording" (press twice, so it is never an accident; with no lecture it reads "start a new lecture") and "close Hevanti" (also twice). When a lecture is saved, a card says so with the course, the minutes and the slides, in the floating window, or above the round button when the window is closed.
- **The marks.** One click on ★, also Ctrl+Alt+M, marks the moment without stopping to listen (older lectures may still show "?" marks from before 2.13; they are kept). After the lecture, the "my marks" tab of the lecture and of the course lists every mark with what was said just before it, opens the lecture 8 seconds before the mark, and can ask an AI to explain them all. In the transcript the line said just before a mark is highlighted in yellow with a ★ (and "מסומנת" for a screen reader).

Everything else supports these two.

## Also in Hevanti

- **Quick start:** when Hevanti opens (after the first agreement, with a Gemini key and the Hebrew transcription model on the computer), a small window in the middle of the screen asks only two things, the course (chosen from a window title when it can, or a new one made right there) and the kind (live Hebrew, live English, recorded), and "Start" runs the transcript in the background. "Open the app" shows the home screen without starting anything (it brings back the app window if one is already open, instead of opening another); it can be turned off in the settings. It is also the only way to start a lecture from the home screen: when you press "start a lecture" there, the app steps aside to the taskbar once this window has drawn itself.
- **Home by state:** the home screen shows what matters now: the first time, steps that open one after another (connect the answers; download the Hebrew transcription model, about 1.6GB, only when "download" is pressed, with a progress bar, the reason, when the internet drops it waits and goes on by itself from the same place, "try again" when it fails and "start again" when it looks stuck (what came down stays); on a computer with an NVIDIA card Hevanti cannot use yet, the one-click install of its libraries; each of the last two can be skipped, for this run only, and is offered again the next time (after a skip with no Hebrew model the top bar says so, unless the English model is there; the Hebrew model can also be downloaded from the settings, tab "מתקדם"); then a first lecture; the English model is downloaded only when an English lecture is started); during a lecture, the time, the last three lines, the marks so far and the last slide, with the floating window, ★ and stop; after a lecture, its marks, each opening 8 seconds before; on a regular day, "continue where you stopped" (the last lecture, at its first mark), your courses and the last three lectures. Home never starts a lecture itself: every "start a lecture" opens the quick-start window.
- **The right course, without stopping:** a lecture that started with no course offers the course whose name is on its first slide (read here, with Tesseract), in the floating window and in the lecture view: one press to take it, or "not now". The course of a recording lecture can also be changed in the lecture view; the lecture moves to that course when it is stopped and saved. A recorded lecture with video gets the same offer in the floating window, and moves when it is closed; with no course, the floating window shows the recording's name. Nothing changes by itself.
- **Live, recorded and YouTube lectures:** Zoom, a broadcast or anything playing on your computer; a file or a link (Drive, Dropbox, OneDrive, Zoom, Panopto through a bookmark); a YouTube video in YouTube's own player. Recordings open in a player synced with the transcript.
- **Answers inside Hevanti:** with the student's own free Gemini API key (Google AI Studio, no credit card). No Hevanti server. The key is stored encrypted (Windows DPAPI); a key that cannot be encrypted is not saved. When Gemini blocks or cuts an answer, the reason is shown under it, and a live question tries at most two models within about 25 seconds. Without a key, a question can be copied with the last five minutes to ChatGPT, Gemini or Claude in one click; with a key, those buttons stay hidden unless you turn them on in Settings, Advanced.
- **Slides:** a picture of every new slide or board, read offline with [Tesseract](https://github.com/tesseract-ocr/tesseract) (settings, tab "צילום וטשטוש", say whether it works and install it with one click, with Windows' permission); with your own Gemini key, formulas and handwriting are read by Gemini as LaTeX (on by default once a key is saved; slides that are not clearly plain printed text (formulas, handwriting, pictures) are sent to Google - plain printed text is read on your computer; it can be turned off in Settings, in the "התאמת התשובות" tab). Capture the whole screen, one window or a part of it, pause it (also Ctrl+Alt+P, from any program; the transcript goes on), mosaic areas, delete pictures for good.
- **After the lecture:** the saved lecture has the whole transcript, a free question on it, your marks with an explanation of each moment (or of all of them at once), and the questions you asked. A summary, a mock exam or a formula sheet is made in your own AI app, connected to Hevanti (below), which reads the lectures itself and does not use the free Gemini quota. Every question and answer is kept in the lecture's folder (`שאלות ותשובות.md`).
- **Courses:** a folder per course in "הקורסים שלי", a course page (tabs "ההרצאות", "סימונים" and "סילבוס ומילון": lectures, marks, and the syllabus and glossary that improve transcription: the course name and its terms are given to the model as hotwords), search across everything that was said, one-click backup of the whole library to a ZIP file (Documents folder; downloaded recordings are not included), deleting a lecture or course also deletes the recording Hevanti downloaded for it, and suggested terms for 55 common courses ([`course_terms.json`](System/Program/course_terms.json)) that improve transcription.
- **Connect your own AI:** a small MCP server lets Claude for desktop, ChatGPT (Codex) or Gemini (`agy`) read the lecture themselves ("what is he saying now?"). Optional cloud sync copies transcripts to your own Google Drive or OneDrive for AIs that cannot read your computer.
- **Keeping up:** on a computer with no graphics card, a Hebrew lecture is written in longer pieces (20-28 seconds instead of 10-18: Whisper always works on a 30-second window, so a longer piece costs about 40% less work for the same words, measured on a laptop) and the quick draft covers what was said since the last piece; English and YouTube keep the short pieces. When the transcript is behind what is being said (on a graphics card: over 10 seconds; with no graphics card: more than a whole piece and a few seconds, since a wait of about half a piece is normal there), the floating window says so, at the left of the "what did I miss" row ("מאחר ב־N שניות", with a clock; pointing at it says the answer does not include the last seconds yet). On a computer too slow for the lecture, sound that has waited more than about five minutes is skipped (Hevanti says how many seconds) so the transcript goes on from now instead of falling further behind.
- **Accessibility:** text and interface size, reading spacing, high contrast, no motion, screen-reader announcements, a keyboard-friendly floating window; the recording player follows the same settings, and its transcript lines and marks work with the keyboard; tabs move with the arrow keys.
- **How to use:** a 40-second silent video inside the app (the "איך משתמשים" tab). What changed in each version: [`System/VERSION.txt`](System/VERSION.txt).

## Download and install

**Windows:** download `Hevanti-Setup.exe` from the [latest release](https://github.com/pechter-roei41/hevanti/releases/latest) and run it. It installs for your user only (no administrator), with its own Python and every package inside; your lectures are kept in `Documents\הבנתי`. The same app as a folder: `Hevanti.zip` - extract it, double-click `Install`, then `Hevanti`.


**Virus scan:** [`Hevanti-Setup.exe` 2.26 on VirusTotal](https://www.virustotal.com/gui/file/c31b0fd05e64b6a50fa212c8f1888f9ef34db66d05dc90e6b28d893765af64cc/detection): none of the 62 engines that scanned it flagged it as malicious (scanned 29.11.2026). SHA-256: `c31b0fd05e64b6a50fa212c8f1888f9ef34db66d05dc90e6b28d893765af64cc`. The installer is not signed yet, so Windows may still show "Windows protected your PC" once. A scan describes one exact file; later releases are scanned again.

## Privacy

The full policy is [PRIVACY.md](PRIVACY.md) and the terms of use are [TERMS.md](TERMS.md); both come with the installer, and the app and the website link to them. In short:

- Transcripts and screenshots stay on your computer. The app only listens on `127.0.0.1`.
- There is no Hevanti server. Once you save your own Gemini key, two things go to Google's Gemini API: when you ask (Answer here), the question, the last minutes of the transcript, the text of earlier slides and the current slide; and, because reading formulas and handwriting is on by default with a key, every saved slide picture that is not clearly plain printed text (or every slide picture, if you turn on "send every slide" in Settings, Advanced). The second can be turned off in Settings, in the "התאמת התשובות" tab. The connector (`hevanti_mcp.py`) only reads files from the "הקורסים שלי" (My Lectures) folder, and only when your AI asks for them. What your AI reads is sent to its provider like any other conversation with it.
- "Sync to the cloud" is off until you turn it on; then your transcripts are copied to your own Google Drive / OneDrive.
- **Responsibility:** Hevanti is provided as is, without warranty of any kind (see [LICENSE](LICENSE)). Using it, including recording, transcribing and saving lectures and slides, is entirely the user's responsibility. **Each user must check the rules of their own institution and lecturer before using it.** The author and contributors are not liable for its use. Full policy: [CODE_SIGNING.md](CODE_SIGNING.md#privacy).

## How it is built

| File | What it does |
|---|---|
| `System/Program/live_transcribe.py` | Everything on the computer side: transcription ([faster-whisper](https://github.com/SYSTRAN/faster-whisper) with the Hebrew model from [ivrit.ai](https://huggingface.co/ivrit-ai)), screenshots, the local server, courses, YouTube and the AI connection |
| `System/Program/app.html` | The app (opens in the browser) |
| `System/Program/player.html` | The player for recorded lectures |
| `System/Program/mini.html` | The small always-on-top question window (Ctrl+Alt+Q) |
| `System/Program/quick.html` | The quick-start window: course, kind of lecture, "Start" (opens in the middle of the screen when Hevanti starts) |
| `System/Program/media/teaser.mp4` | A 40-second silent video at the top of the how-to page (the floating window over a full-screen lecture, a question, "what did I miss", a ★, then the home card that leads to the marks, the list of marks, and one opened in the transcript; 1920x1080, lecture by Dvir Ross, CC BY, credited on the page, the lecturer's face blurred). Also on the website. |
| `System/Program/fonts/` | The two fonts of the app, Secular One and Assistant (SIL Open Font License, the licences are in the folder) |
| `System/Program/katex/` | [KaTeX](https://katex.org) (MIT), draws the formulas in the answers |
| `System/Program/ask.js` | The "ask AI" box |
| `System/Program/hevanti_mcp.py` | The AI connector (MCP server, standard library only): `now`, `transcript`, `slide`, `search`, `moment` (where a topic was explained), `lectures`, plus the prompts `exam`, `summary`, `find_moment` |
| `System/Program/course_terms.json` | Suggested glossary terms per course, matched by the course name. Corrections and new courses are welcome |
| `Install.bat`, `System/get_python.ps1`, `System/install_ocr.*` | Windows setup: the packages into Hevanti's own Python, and Tesseract with the Hebrew and English language files |
| `tools/build_zip.py` | Builds `Hevanti.zip` (with the embeddable Python) |
| `installer/hevanti.iss`, `tools/build_setup_dir.py` | `Hevanti-Setup.exe` (Inno Setup): per-user, its own Python with the packages inside |
| `tools/test_*.py` | Tests run on every push (`.github/workflows/tests.yml`); `test_core.py` and `test_core_ui.py` cover the core: the marks, the first-time consent, the ask box and the floating window and its menu; `test_home_modes.py` covers the four states of the home page |

New version: push a tag `v<version>`, the same number as the version in the code (for example `v2.22`; see "Releasing a version" in `CLAUDE.md`). GitHub Actions builds both ZIPs and attaches them to a release, and the app tells students that an update is available.

Code signing: see [Code signing policy](#code-signing-policy).

## Contributing and issues

Found a bug? [Open an issue](https://github.com/pechter-roei41/hevanti/issues) with a screenshot and `System\error_log.txt`. Pull requests are welcome, and a good first one is adding your course to `course_terms.json`: its name, the words its name may contain (`match`), and 20-30 terms, most important first.

## Code signing policy

**The installer is not signed yet**, so Windows shows "Windows protected your PC" ("Windows הגן על המחשב שלך") once. Signing is planned through [SignPath.io](https://about.signpath.io) and the [SignPath Foundation](https://signpath.org): the first application was declined for lack of proof of users, and the project will apply again once it has them.

- What is signed: `Hevanti-Setup.exe`, built from the tagged commit by the public [release workflow](.github/workflows/release.yml). Nothing built on a personal computer is signed.
- Committers, reviewers and approvers: the Hevanti maintainer ([pechter-roei41](https://github.com/pechter-roei41)).
- Privacy: Hevanti runs on your computer and sends information to other systems only in the cases listed in the [privacy policy](CODE_SIGNING.md#privacy-policy): your question to Google's Gemini with your own key, the model download and the update check. The website serves its own font, so a visit does not send a request to Google Fonts.

## License

[MIT](LICENSE) © 2026 Hevanti contributors. Third-party models and libraries are downloaded from their own sources and are subject to their own licenses. Lectures and slides belong to whoever created them: use them for personal study, according to your institution's policy.
