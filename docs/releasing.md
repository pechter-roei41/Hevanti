# Releasing Hevanti, the in-app guide and the video

<!-- Moved out of CLAUDE.md on 17.12.2026 to keep its always-loaded context small. Keep it up to date like CLAUDE.md. -->

## Version history

Open-source (MIT) lecture companion for Israeli university students, Windows only. Current version 2.34 (released on 18.12.2026 as the tag `v2.34`; its installer scanned on VirusTotal the same day: 0 of 64 engines); before it v2.33 of 17.12.2026, not scanned on VirusTotal; v2.32 of 13.12.2026, its installer scanned on VirusTotal the same day: 0 of 64 engines; v2.31 of 10.12.2026, its installer scanned on VirusTotal on 11.12.2026: 0 of 60 engines; v2.30 of 8.12.2026, its installer scanned on VirusTotal the same day: 0 of 59 engines; v2.29 of 7.12.2026, v2.28 of 30.11.2026, v2.27 of 30.11.2026, v2.26 of 29.11.2026 (its installer scanned on VirusTotal the same day: 0 of 62 engines), v2.25 of 29.11.2026, v2.24 of 29.11.2026, v2.23 of 26.11.2026, v2.22 of 19.11.2026 and v2.21 of 12.11.2026, which holds 2.20 too. The history was rewritten on 12.11.2026, so older commit hashes quoted elsewhere no longer exist).

## Releasing a version

Once everything for the release is merged, and before the version number changes:

1. **Wording:** go over the Hebrew texts changed since the last release (app, in-app guide, small windows, messages from `live_transcribe.py`, `System/VERSION.txt`, site) with the humanizing skill (`hebrew-writer`), by the grammar rules in `DESIGN.md`.
2. **Design:** go over the screens changed since the last release with the design skill (`impeccable`), light and dark, by `DESIGN.md`.

Both come before the tests and the real-lecture checklist, because they change the app.

The version number is in several places; change them together:
1. `VERSION` and `VERSION_DATE` in `System/Program/live_transcribe.py` (the update check compares against the latest GitHub release, so never go below the current number).
2. `installer/hevanti.iss` (the comment line and `AppVersion`).
3. `System/VERSION.txt` (new "מה חדש" block on top, and the header line and date). Between releases the notes gather in a block called "מה חדש בגרסה הבאה" there, and "Next version (not released)" in `CHANGELOG.md`: give both the number at the release (`test_release_files.py` fails while the new number has no block).
4. `README.txt` (the version line).
5. README's VirusTotal line (version, link, hash) only after a new scan of the new installer.
6. `PRIVACY.md` and `TERMS.md`: the version and the date, in the Hebrew line on top and in the English part (`test_release_files.py` checks the version).
7. `site/index.html`: the size of the download next to both download buttons, if it changed (about 100MB in 2.34).
8. A dated entry in the private `DECISIONS.md` (see CLAUDE.md) for any decision behind the release.

Then run the tests, do the real-lecture checklist, and tag `v<version>`.

## The in-app guide ("איך משתמשים")

It lives in `app.html`, section `#vHow`; there is no online guide any more (removed 16.11.2026). Parts: video (40 seconds, `media/teaser.mp4`), חיבור לתשובות, בהרצאה, אחרי ההרצאה, מראה ונגישות, פרטיות, משהו לא עובד. The video credits Dvir Ross (CC BY). **When a feature, a button, a shortcut or a setting changes, update the guide, the README, `PRODUCT.md` and `VERSION.txt` in the same change.** The video is made again if the flow it shows changes. Keep the app's wording simple and in Hebrew, with as little English as possible.

Shortcuts (global, registered with `RegisterHotKey`): Ctrl+Alt+Q floating window, Ctrl+Alt+M mark ★, Ctrl+Alt+P pause screenshots (transcription continues). The action of a shortcut and its beep run on their own thread, so a slow one cannot stop the listening. A ★ pressed while the model still loads is kept and written at its own time when the transcript starts (`early_marks`); the keys are registered from the start of a lecture, also while the model loads, and `App._run` gives them back however it ends. A mark made with the keyboard shows "★ סומן" in the floating window (`APP.mark_n` in `/api/app`) or above the round button when the floating window is closed (a native window drawn with Pillow). The round button now stays for as long as Hevanti runs (`mini_button_wanted` is always true: it cannot be turned off since 30.11.2026, and an old `"mini_button": false` is ignored; 12.11.2026); the red dot shows only a live lecture being recorded. While it is on, closing the app window does not close Hevanti (`_button_keeps_running`): it closes with the black window. "התחלת הרצאה חדשה" (in the floating window's "⋯" menu when no lecture runs) closes the floating window and opens the quick-start window on the side. A small window left open from an earlier run reloads itself (`RUN_ID`).

## The how-to video

`System/Program/media/teaser.mp4` (poster `teaser-poster.jpg`): 40 s, 1920x1080, **no audio**, captions on screen, 4.9 MB (filmed again for 2.23 with the new floating window; its end was filmed again on 29.11.2026 and again on 8.12.2026, after the saved-lecture home state was removed). It shows a full-screen lecture, the green round button at the bottom right, a question and its answer, "מה פספסתי" (7 minutes), a ★ with "★ סומן", then the home page after the lecture with its "להמשיך מאיפה שעצרת" card and "לעבור על הסימונים", the lecture's "הסימונים שלי" tab, and a mark opened with "בתמלול" in the transcript on its yellow `mark-line`. No frame shows a version number: the app's top bar is kept out of every shot. The lecture is by Dvir Ross (CC BY), credited under the video and on the website; the lecturer's face is blurred. It is served at `/teaser.mp4` and `/teaser.jpg` and is the only video in the app and on the site.

The earlier one-minute video (`howto.mp4`, version 2.20, with clickable chapters) was removed on 15.11.2026. Its recording tools were removed too; the teaser was made outside the repository.

If the flow the teaser shows changes (a button, the quick-start window, the floating window), make it again and check every frame for anything personal first.
