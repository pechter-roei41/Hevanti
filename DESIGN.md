---
name: Hevanti (הבנתי)
description: A lecture companion drawn by time. A cream ground, a pale green band on top, lines instead of cards, and the lecture as a time axis, in the app and in its small windows (floating window, quick start, player); the floating window keeps round buttons. One green action, yellow only for marks.
colors:
  paper: "#F6F3E9"
  sheet: "#FFFFFF"
  sunk-paper: "#ECE7D8"
  ink: "#17261F"
  ink-muted: "#56625B"
  hairline: "#DDD7C4"
  board-green: "#1B6E4B"
  board-green-soft: "#DCEBDF"
  board-green-line: "#74907C"
  highlighter: "#F7D44C"
  recording-red: "#C2412D"
  caution-paper: "#FBF0DA"
  caution-ink: "#6B5020"
  mark-line: "#F7DD7B"
  night-paper: "#14181C"
  night-sheet: "#1C2227"
  night-sunk: "#272E35"
  night-ink: "#EAEFF3"
  night-muted: "#A6B2BD"
  night-hairline: "#2F3840"
  night-green: "#5BC79A"
  night-green-soft: "#25382B"
  night-green-line: "#587562"
  night-green-shine: "#7F9E8B"
  night-highlighter: "#E8C547"
  night-recording: "#FF7A63"
  night-mark-line: "#594E25"
  axis-ground: "#F6F3E9"
  axis-surface: "#FFFFFF"
  axis-sunk: "#ECE7D8"
  axis-ink: "#17261F"
  axis-muted: "#56625B"
  axis-line: "#DDD7C4"
  axis-edge: "#857F6B"
  axis-head: "#DCEBDF"
  axis-track: "#BFD9C9"
  axis-tick: "#1B6E4B"
  night-axis-ground: "#14181C"
  night-axis-surface: "#1C2227"
  night-axis-sunk: "#272E35"
  night-axis-ink: "#EAEFF3"
  night-axis-muted: "#A6B2BD"
  night-axis-line: "#2F3840"
  night-axis-edge: "#6E7B87"
  night-axis-head: "#1D3228"
  night-axis-track: "#2F5241"
  night-axis-tick: "#7FDDB4"
typography:
  display:
    fontFamily: "Secular One, Assistant, Segoe UI, sans-serif"
    fontSize: "clamp(28px, 4.2vw, 40px)"
    fontWeight: 400
    lineHeight: 1.2
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "Secular One, Assistant, Segoe UI, sans-serif"
    fontSize: "26px"
    fontWeight: 400
    lineHeight: 1.2
  title:
    fontFamily: "Assistant, Segoe UI, Arial Hebrew, Arial, sans-serif"
    fontSize: "18px"
    fontWeight: 800
    lineHeight: 1.3
  body:
    fontFamily: "Assistant, Segoe UI, Arial Hebrew, Arial, sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "Assistant, Segoe UI, Arial Hebrew, Arial, sans-serif"
    fontSize: "14px"
    fontWeight: 700
    lineHeight: 1.4
  code:
    fontFamily: "Consolas, Cascadia Mono, ui-monospace, monospace"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.4
rounded:
  axis: "0px"
  box: "4px"
  sm: "8px"
  md: "12px"
  pill: "999px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "14px"
  lg: "22px"
components:
  button-primary:
    backgroundColor: "{colors.board-green}"
    textColor: "{colors.sheet}"
    rounded: "{rounded.md}"
    padding: "9px 18px"
  button-ghost:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.board-green}"
    rounded: "{rounded.md}"
    padding: "7px 15px"
  card:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    rounded: "{rounded.box}"
    padding: "16px 18px"
  time-axis:
    backgroundColor: "{colors.axis-track}"
    textColor: "{colors.axis-ink}"
    height: "44px"
  pill:
    backgroundColor: "{colors.sunk-paper}"
    textColor: "{colors.ink-muted}"
    rounded: "{rounded.pill}"
    padding: "3px 12px"
---

# Design System: Hevanti (הבנתי)

## One Look

The app was redesigned on 24.12.2026, and its small windows after it, so "The Time Axis" is the look of everything: the app (`app.html`), the floating window (`mini.html`, and `body.pipbody` in `app.html`, the one the browser opens), the quick-start window (`quick.html`) and the player (`player.html`). What the three windows do their own way is under "The small windows" there.

Not up for change: the logo, Board Green, yellow for the ★ mark only, the two fonts, Hebrew right to left, the dark theme, the accessibility options, one solid green per screen. The sections after "The Time Axis" say how the parts behave; where they disagree with it on how something looks (ground, cards, corners, sizes, selected states), "The Time Axis" wins. Paper, Sheet, Sunk Paper, Ink and Hairline there are the same colours as Axis Ground, Surface, Sunk, Ink and Line.

## The Time Axis

**North star: a lecture is a stretch of time.** Its length, the slides that changed, the moments the student marked and the questions asked are one drawing, and the drawing is the way back in. It runs from right to left, as Hebrew reads: the start is at the right.

### The axis and the band
- **The axis** (`timeAxis`): 44 px high, Axis Track. A 2 px line in Axis Tick is a new slide, a 28 px ★ is a mark, a green bubble in a lane above is a question; hours and minutes from the start are written under it. It is on home (the last lecture) and on top of a saved lecture, where it stays in sight while the page scrolls (wide and tall windows only).
- **Pointing** shows a small card: the picture of the slide that was on the screen, the hour (as the transcript writes it), the time from the start, and what is there ("שקף 4 מתוך 8", "★ רגע שסימנת", the question). It never covers the axis itself and stays inside it at both ends. Within 14 px of a ★ or a bubble, that one is chosen.
- **Pressing** opens the moment in the transcript (a ★ opens 8 seconds before it) or the question in its tab. The slide of that moment is then lit on the axis.
- **Keyboard and screen reader:** the axis is one control, a slider, never a button per slide. The left arrow goes on in time to the next slide, mark or question, the right arrow goes back, Home and End jump to the ends, Enter opens, Esc hides the card. Every stop is said in words.
- **The band** (`timeBand`) is the same drawing at 10 px, a picture only: in the week and in the ledger. In the ledger its width is the length of the lecture against the longest one in the library.

### Colour
Cream ground and warm greys by day (Roei, 24.12.2026: a white ground was tried first and felt less like Hevanti). Slides and yellow marks stay the only colourful things on the page. The night is a neutral blue-grey.
- **Axis Ground** (#F6F3E9, night #14181C), **Axis Surface** (#FFFFFF, night #1C2227: only what floats over the page, such as a dialog, a menu or the pointing card, and small raised things such as a shortcut key), **Axis Sunk** (#ECE7D8, night #272E35: the slots of the week, quiet buttons), **Axis Ink** (#17261F, night #EAEFF3), **Axis Muted** (#56625B, night #A6B2BD), **Axis Line** (#DDD7C4, night #2F3840: rules between rows), **Axis Edge** (#857F6B, night #6E7B87: the edge of a field or a choice group, at least 3:1).
- **Axis Head** (#DCEBDF, night #1D3228): the band across the top. The current tab is a piece of the ground colour in it.
- **Axis Track** and **Axis Tick** (#BFD9C9 and Board Green, night #2F5241 and #7FDDB4): the axis itself.
- A line opened from a mark or a search is Board Green Soft here, and so is the line that plays now in the player: yellow is only the ★.

### Layout and shape
- At most 1320 px wide, 32 px at the sides (14 px on a narrow window). Sections are 30 px apart on home.
- **Lines, not cards.** Parts are divided by a 1 px rule; nothing sits in a rounded box, except a dialog. No shadow except on what floats (the pointing card, a menu, a dialog).
- **What one presses or writes in is round; what shows time is straight** (Roei, 24.12.2026). The app, the player and the quick-start window use the same variables:
  - `--r-control`, 12 px: buttons (solid, ghost, quiet, icon), text boxes, search boxes and lists to choose from, the tabs of the top bar, the settings parts, a menu.
  - `--r-small`, 8 px: a small button inside a row of a list (a lecture's "מעבר על ההרצאה" and "⋯", a mark's "הסבר"), an item of a menu.
  - `--r-axis`, 0: the axis and the bands, everywhere.
  - Notices, dialogs, the week's slots and pictures stay at 4 px.
- **A strip** (the courses, the parts of a lecture, the parts of a course) is one joined piece: 12 px at its four outer corners only, none between the items. The strip cuts the background of an item at the corner, and the keyboard ring is drawn inside the item, so it is whole. When the strip wraps, each row is filled to its end and a line divides the rows. On a narrow window (up to 720 px) the courses are separate buttons, each with its own 12 px.
- Page title 28 px Secular One; section titles 18 px, 800; text 16 px; the transcript stays 17 px.
- **Home, a regular day:** the title with its two ghost buttons; "להמשיך מאיפה שעצרת" with the lecture's name (Secular One 26 px, a press opens its first mark), the axis, and the one solid green ("לעבור על הסימונים ←", or "פתיחה" when it has no marks); "הרצאות אחרונות" as a week of a timetable; the courses as rows.
- **The week:** Sunday to Thursday, with Friday and Saturday only when they have a lecture. This week, and while it is still empty the last week that has lectures; the title says which ("השבוע", "השבוע הקודם", "השבוע של 29.11"). Below 720 px the days go one under the other and empty days are left out.
- **My courses, the ledger:** the course's name at the right, its lectures as rows: date, name, band, actions. All the row's buttons are ghost; the solid green is "לדף הקורס" when one course is chosen.
- **A saved lecture:** the axis, the tabs, and in "ההרצאה" the transcript beside a 340 px column with the question, the summary and the line about the AI app. Below 1000 px it is one column and the transcript is folded, as before.
- **Selected is one shape:** Board Green Soft with ink and 800, for a tab, a course filter and a settings part. (The top tabs are the exception: a piece of the ground in the green band. A small choice such as the language also has a green ring.) Tabs that belong together are one strip with an Axis Edge outline: a saved lecture, a course, the course filter.
- **A lecture that runs:** the title with its actions, then the transcript over the whole width; the side column (340 px: question, last picture, what is photographed) opens beside it, its parts divided by lines. "מקליט" is a red outline on the ground colour, never a red tint on the green band.
- **YouTube:** the player and the question in the wide column, the transcript beside them. The bar under the player is what was already transcribed, in Board Green on Axis Track; it runs left to right, as the player does.
- **A course:** a strip of three tabs; the lectures are the ledger's rows with their bands. In "סימונים" the solid green is "הסבר לכל הרגעים", in "סילבוס ומילון" it is "שמירה"; the others there are ghosts.
- **Settings:** the parts at the side, the chosen one beside them, at most 860 px wide, its sections divided by lines.
- **The first time:** the steps at the right, and beside them the video and what stays on the computer.

### The small windows
- **The floating window** changes gently: it is small and used in the middle of a lecture. The ground is cream all over, the title row too, with an Axis Edge line under it. An answer has no box, only a 2 px Axis Track line beside it (Recording Red when it failed). Notices and cards have 4 px corners, the text box 12 px. **Every button keeps its round corners** (Roei, 24.12.2026): the 3/7/15 pills, ★, "⋯", the send button, the example questions, "עוד פרטים" and "תן דוגמה", the buttons of the cards and the items of the menu; so do the question bubble and the menu itself, which holds round items.
- **The quick-start window:** its title sits in the green band. Buttons and boxes are 12 px. The kinds of lecture are one row divided by lines, 12 px at its outer corners only, the chosen one Board Green Soft with a green ring. A notice is 4 px.
- **The player:** the green band on top; buttons and the search box are 12 px, as in the app; the transcript is a column of rows divided by hairlines, with no card around it. The line that plays is Board Green Soft; a marked line that plays stays yellow with a green ring.
- **The player's axis** sits right under the video and always shows. It runs **from left to right**, as the video's own controls do, unlike the axis in the app. Axis Track is what is already transcribed, Axis Sunk what is not yet; a slide, a ★ and the pointing card are drawn as in the app, and a 3 px line in Ink is the place now. Under it are up to six times, evenly spread, and fewer when they would touch (a narrow window, large text). Pressing plays from there (a ★ from 8 seconds before it). It is one slider: the right arrow goes on in time to the next slide or mark, the left arrow goes back, Enter plays, Esc hides the card.

## Overview

**Creative North Star: "The Open Notebook, Read by Time"**

Hevanti is designed to sit on a page, not on a screen. The ground is cream paper, the surfaces are white sheets with a hairline edge, the headings are set in a warm, rounded Hebrew display face, and exactly one thing per screen is allowed to be solid green: the next action. Yellow is the highlighter: it marks a moment (★) and it is used nowhere else.

The student is listening to a lecture while using it, so the system is quiet. Surfaces are flat, spacing is generous, and the interface never competes with the lecture. The dark theme is a neutral blue-grey. Right-to-left Hebrew is the primary reading direction, and every layout is built for it first.

**Key Characteristics:**
- One solid-green action per screen; everything else is a hairline outline or a quiet fill.
- Flat: tonal layers and a 1px hairline, no shadow on any part of a screen.
- Hebrew first and right-to-left: empty text boxes start at the right, shortcut keys stay left-to-right.
- Hebrew grammar: Hevanti speaks of itself in the masculine ("הבנתי מתמלל", "הבנתי בודק"); the student is addressed in a form that fits everyone (plural "תפתחו", infinitive "לבחור", impersonal "בוחרים", or the written "שלך"), never "אתה" or "את". A message that asks for an action uses the plural ("בדקו את החיבור ונסו שוב"), not a bare infinitive ("לבדוק..."); a button names its action ("שמירה", "הורדה"). A slide is "שקף" everywhere the student reads; "שקופיות" stays only as the folder's name and in the markers that the code and the connected AI read. Never write "נכון להיום" ("as of today") in anything a student reads: say what is true, and change the text when it changes (`tools/test_core.py` checks).
- Cream paper by day, a neutral blue-grey at night.
- One logo, drawn the same at every size: a bubble with a short tail and the letter ה.

## Colors

A cream-and-board-green palette with a highlighter yellow. Neutrals lean warm; the single accent is a deep board green.

### Primary
- **Board Green** (#1B6E4B, night #5BC79A): the one action per screen, selected states, links. (The logo bubble is the day colour in both themes; it is not this token.) Text on it is white by day and a near-black green (#0E1A14) at night.
- **Board Green Soft** (#DCEBDF, night #25382B): icon plates, selected tabs, the quiet banner behind a suggestion (for example "install the NVIDIA libraries").
- **Board Green Line** (#74907C, night #587562): only the three waiting lines of an answer, a mid green-grey that is 3.1:1 on paper and 3.5:1 on a sheet (night 3.4:1 and 3.1:1). The light that crosses them is Board Green Soft by day and Night Green Shine (#7F9E8B) at night.

### Secondary
- **Highlighter** (#F7D44C, night #E8C547): the ★ mark, the highlighter band over a transcript line the student marked (the **Mark Line** token, #F7DD7B, night #594E25: the highlighter at 70% over paper, and at 30% over the night paper; text on it stays ink), and nothing else. Never a button, never decoration.

### Tertiary
- **Recording Red** (#C2412D, night #FF7A63): a lecture in progress (the pill and the pulsing dot), and destructive actions.

### Neutral
- **Paper** (#F6F3E9, night #14181C): the page ground.
- **Sheet** (#FFFFFF, night #1C2227): only what floats over the page.
- **Sunk Paper** (#ECE7D8, night #272E35): inset fills, pills, empty-state bars.
- **Ink** (#17261F, night #EAEFF3) and **Ink Muted** (#56625B, night #A6B2BD): text. Muted text keeps at least 4.5:1 on paper, sheet and sunk paper.
- **Hairline** (#DDD7C4, night #2F3840): every card edge and divider.
- **Caution Paper / Ink** (#FBF0DA / #6B5020): a warning, as a pill ("חסר מפתח" in the top bar when there is no key, the transcript-lag pill in the floating window) or a bar with a ghost button.

### Named Rules
**The One Green Rule.** On any screen, only one control is solid green. Everything else, however useful, is a ghost button or a text link.

**The Highlighter Rule.** Yellow means "marked by the student". On a marked transcript line it is the highlighter band behind the line; it is never used as a button, a card background or an accent. A mark never relies on yellow alone: the line also carries ★ and the words "מסומנת" for the screen reader.

## Typography

**Display Font:** Secular One (with Assistant, Segoe UI)
**Body Font:** Assistant (with Segoe UI, Arial Hebrew, Arial)
**Label/Mono Font:** Consolas (with Cascadia Mono), only for code, timestamps and shortcut keys.

**Character:** A friendly, slightly rounded Hebrew display face for the few headings, and a clean, very readable Hebrew text face for everything else. Both ship with the program (no network font loading).

### Hierarchy
- **Display** (400, clamp(28px, 4.2vw, 40px), 1.2): the page title only ("מה לומדים היום?", "הגדרות").
- **Headline** (400, 26px, 1.2): the title of the one primary card.
- **Title** (800, 18px): card titles and section headings.
- **Body** (400, 17px, 1.6): all running text; keep lines near 65 to 75 characters.
- **Label** (700, 14px): pills, small buttons, tab counters.
- **Code** (400, 13px, Consolas): timestamps and keyboard shortcuts, always set left-to-right and isolated.
- **The floating window** is small: its body text is 16px, and the secondary line and the buttons of its cards ("עצרת מיד", "נשמרה") are Label.

### Named Rules
**The Few Headings Rule.** Secular One appears only on page titles and on the name of the last lecture at home. Never use it for body text or controls.

**The Isolated Keys Rule.** A shortcut such as Ctrl+Alt+Q is wrapped in a left-to-right isolated span, so the order never flips inside Hebrew text.

## Layout

A single centered column, maximum 1240px wide, with 16px side gutters and about 22px above the first heading. The home page shows one of two states: "בואו נתחיל" (no key: the steps, beside the 40-second video and a privacy note) and a regular day. A lecture that runs or was just saved does not change it (30.11.2026); while one is recorded the heading row shows one ghost button, "למסך ההרצאה" with a red dot, that opens the lecture screen, in place of "התחלת הרצאה" and "הרצאה מוקלטת או ביוטיוב". The regular day is described in "The Time Axis". At most one bar shows above the state. In the first state the main card is 1.6fr, side column 1fr; below 760px the side column goes under the main card. The live-lecture and course pages use two columns (transcript 1.6fr, side panel 1fr) that become one column below 900px. Spacing rhythm is 6, 10, 14 and 22px; groups are tight and sections are separated by space rather than boxes. On the live-lecture page the side panel (the question box, the last screenshot, what is photographed) is closed by default and the transcript takes the whole width (12.12.2026); a button at the end of the transcript's search row opens and closes it (`aria-expanded`), and the choice is saved (`live_panel`). Closed, that button is the screen's one solid green; open, it is a ghost button and "תשובה כאן" is the solid one. Spacing rhythm is 6, 10, 14 and 22px; groups are tight and sections are separated by space rather than boxes. Nothing may scroll sideways at any width from 320px.

## Elevation & Depth

Flat by default. Depth comes from tone (paper, sheet, sunk paper) and a 1px hairline, not from shadows. Modals and toasts sit on a scrim with one large soft shadow.

### Shadow Vocabulary
- **Dialog** (`box-shadow: 0 18px 48px rgba(0,0,0,.25)`): modals only.
- **Floating button** (native, two black layers per 56 px: 1 px down, blur 1.2, 22% and 4 px down, blur 4, 30%, alpha-over): the round button at the screen edge only, in its own click-through window.

### Named Rules
**The Nothing Lifted Rule.** No part of a screen is lifted by a shadow; only what floats over it is (a dialog, a menu, the axis card). The floating button has one too: it floats over other programs (a lecture, a slide deck), not on a screen of Hevanti, and its shadow keeps it apart from whatever is under it.

## Shapes

What one presses or writes in is 12px (8px for a small button in a row of a list), what shows time is 0, and notices, dialogs and slots are 4px: the values and their variables are in "The Time Axis". The floating window keeps the round corners it had: 12px, the pills 999px, with its menu and the question bubble. Edges are always a 1px hairline (1.5px on ghost buttons, 2px in high-contrast mode). No side stripes: a state is shown with a dot, a tint or an icon, never with a thick border on one side. Icons are drawn line icons in one stroke weight (2px), never emoji.

## Components

### Buttons
- **Shape:** 12px radius (8px in a row of a list), 9px 18px padding, 700 weight.
- **Primary:** Board Green fill with white text. Used once per screen.
- **Ghost:** transparent with a 1.5px green outline and green text; the default for every other action.
- **Quiet:** Sunk Paper fill with ink text, for low-priority actions (report a problem, close the app).
- **Hover / Focus:** (17.12.2026) hover colours a button and never moves it: no rise, no shadow. An outline or quiet button (ghost, chips, the quick-start kinds, course cards, the floating window's pills) fills with Soft Green `--accent-soft`, like the home "התחלת הרצאה"; a red outline button fills with the surface and its border goes red; a solid green button brightens slightly. The change is instant, the same with motion on or off. Focus shows a 2px green outline with a 2px offset.
- **How Hevanti answers (settings, key tab, top box):** four radio rows (the Gemini key; my Claude / ChatGPT / Gemini subscription), each with a muted note of whether its program is on this computer; the chosen subscription shows its instructions and a ghost "בדיקת חיבור" with a status line. On the first home screen "יש לי מנוי" is a ghost button next to the solid "יצירת מפתח והדבקה", and opens three small ghost buttons (Claude, ChatGPT, Gemini).

### Cards / Containers
- **Corner Style:** 4px.
- **Background:** none (the page ground); Sheet only for what floats.
- **Border:** 1px Hairline.
- **Internal Padding:** 16px 18px. Cards are never nested: a section inside a card is separated by a hairline.

### Pills and Status
Sunk Paper pills with muted text. The recording pill is tinted red with a pulsing dot (static when motion is reduced). A status line shows a green dot when answers are ready; with no key the home page is its "let's start" state and the top bar says "חסר מפתח" in a Caution pill.

### Inputs / Fields
- **Style:** Paper fill, 1px Axis Edge, 12px radius.
- **Direction:** an empty box starts right-to-left (caret and placeholder at the right); typed text follows its own language. Key fields stay left-to-right but their placeholder is right-aligned.
- **Focus:** 2px green outline.

### Navigation
A pill-shaped top bar on a Sheet: logo and name on the right, tabs (בית, הקורסים שלי, איך משתמשים, הגדרות) in the middle, theme switch and status pills on the left. The current tab is a Sunk Paper pill with 800 weight. Below 700px the tabs wrap onto their own row.


**Selected states (see also "The Time Axis").** "Where am I" (the top tabs, the settings menu, the course and lecture tabs) is a Sunk Paper pill or panel with Ink and weight 800. "A choice inside a group" (the course filter, a segmented control, the kind of lecture, a suggested term) is Green Soft with Ink, a green edge and weight 800. Neither is ever solid green or solid ink, because solid green is the one action of the screen.

### The Saved Lecture
Its tabs: "ההרצאה" (a free question on the lecture and the whole transcript, plus a summary saved before 2.29), "הסימונים שלי" and, when there are questions, "שאלות ותשובות". There are no study cards since 6.12.2026. The student's marks are in one place only, the "הסימונים שלי" tab: a row per mark with "בתמלול" and "הסבר" ghost buttons and one "הסבר לכל הרגעים" on top (a long lecture inside Hevanti asks once more before it spends the free quota: the first press shows the warning under the button, the second press goes). The first-time settings tip shows on the home page only.

### The Floating Window
The floating window: a small always-on-top window with the same tokens: a title row (the course name with a recording dot at the start; at the left corner a ★ button with the star in the highlighter yellow and a caution-ink outline, then a "⋯" button), three "what did I miss" pills (3, 7, 15 minutes, written דק׳), a conversation area, and a text box (one line, growing to four, then scrolling; no resize handle) with a small round green send button with an arrow inside it at its left (live only when there is text, and a stop square while an answer comes; named "שליחה" / "עצירה"). "עוד פרטים" and "תן דוגמה" are ghost buttons at the end of the last answer, inside the conversation area (pinned to its bottom edge while the answer is longer than the area), which takes all the height that is left. A 1px hairline under the "what did I miss" row; a 20px fade (paper to clear, no clicks) at the top of the area once the text is scrolled; a 4px round scroll bar with no arrows or track, almost clear until one scrolls or points at it. With no question yet the area shows a small green question-mark bubble, "שאל כל דבר על מה שנאמר בהרצאה", "או לחץ על אחת מהשאלות האלה:" and two ghost example questions. The "⋯" menu (a Sheet card with a hairline and one large soft shadow, opening under the title row at the left; the focused or hovered item is Green Soft with a green edge) holds "שיחה חדשה" (a speech bubble with a plus; only while the box holds a conversation, with a hairline under it, and it then has the focus when the menu opens), "מעבר לאפליקציה", "עצירת הקלטה" (with no lecture: "התחלת הרצאה חדשה"), a hairline, and "סגירת הבנתי" in Recording Red (never on Green Soft: it keeps the Sheet); it opens with Enter, Space or a click, the arrows move, Esc closes it and the focus goes back to the button. It shows exactly one thing to do: ask. Two quiet notices live in it: the warning that the transcript is behind ("מאחר ב-N שניות", a caution pill in the row of the green button, right beside it on its right, never in the title row, which a long course name needs), and the mark message: a small centred card (Sheet, 1px Hairline) with a Mark Line chip holding the ★ in Ink and the word "סומן". The same card, drawn as a native window, shows above the round floating button when a mark is made with the keyboard while the floating window is closed. The sound lines sit under the title row, a Caution Paper box with bold Caution Ink text: muted speakers (no X: it goes when the sound is back), or very quiet sound (a 28px X in Caution Ink closes it until the end of the lecture; muted wins when both are true). The live lecture screen shows the same line above the transcript, with a ghost "סגירה עד סוף ההרצאה" for the quiet one.

The course offer (a course read from the first slide) is a quiet strip: Sunk Paper, Ink text, a ghost "להעביר" and a ghost "לא עכשיו" (green text and edge), in the floating window under the title and in the live view next to the course field.

Sources in an answer are small pills with a drawn clock (a mask, never an emoji) and the time in the code face: a time that can be opened in the transcript is Green Soft with a green edge and green text, one that cannot is an outlined Muted chip with no fill. The conversation sits at the bottom of its area, right above the question box. A question typed in English keeps its punctuation at the end (`dir="auto"`).

The ★ confirms on the button itself: it fills with the Mark Line colour for 1.2 s (with the pop, still when motion is off); the "סומן" card stays for the screen reader. The 3/7/15 pills and the course-offer buttons are 36 px high, 8 px apart. With no key, the window shows one line and one ghost button "חיבור לתשובות" (it opens the app on the settings) instead of a paragraph. The title row wraps its buttons under the course name instead of squeezing it, and the full name is the tooltip. Esc takes back an open question (stop, "delete?", close) before it hides the window; the hovered "לעצור?" keeps its red on the Sheet, never on Green Soft (4.16:1).

Stop, close and "to the app" live in the "⋯" menu, so the title row stays light. "מעבר לאפליקציה" hides the floating window and shows the app on the lecture screen (live, YouTube or the player), using the open app window if there is one. The first press of "עצירת הקלטה" turns it to "לעצור?" with a Recording Red edge and text for 3 seconds (the menu stays open), the second stops; "סגירת הבנתי" asks the same way. When the lecture is saved a card replaces the question box: a Green Soft round chip with a green check, "ההרצאה נשמרה בהצלחה" (bold), the course, minutes and slides in Muted, a ghost "פתיחת ההרצאה באפליקציה" and a ghost "סגירה". The same card shape (Sheet, 1px Hairline, a Green Soft chip with a check, never yellow) shows above the place of the round button, drawn as a native window, when the floating window is closed.

### The Floating Button
A native window, 56 px (drawn at 8 times the size and reduced, so the edge is smooth), at the edge of the screen for as long as Hevanti runs (with or without a lecture; the Recording Red dot is drawn only while a live lecture is recorded, not while it is stopping or saving): a solid Board Green circle (`#1B6E4B`, opaque, no ring, no white) with a soft black shadow under it, the logo as a thin line inside it (Paper `#F6F3E9` bubble stroke 9, the letter ה in Paper, its left leg in Green Soft `#DCEBDF`), and a Recording Red dot (`#C2412D`, 11 px across, with a 1.6 px ring in the colour of the page: Paper by day, Night Paper `#14181C` at night) at the bottom corner on the side of the screen's edge, centred at 80% across and 80% down (20% across on the left side), at the bottom in every corner of the screen (at the top it read as an "unread message" badge on the bubble; the ring stays because red on the green is only 1.21:1, against the ring 4.63:1 by day and 3.36:1 at night); it beats very gently, and is still when motion is off. While a recording is open in the player (nothing is recorded, so not red) the same place holds a **play sign** instead: a White disc 14 px across with a Board Green play triangle pointing right (6.22:1) in a 1.6 px ring of `#1C1B16` (17.25:1), the same in both themes, still (10.12.2026). **Shadow:** two black layers under the circle (per 56 px: a tight one 1 px down, blur 1.2, 22%, and a wide one 4 px down, blur 4, 30%, laid alpha-over), so it reads as a button lifted over the lecture and not as a flat sticker. It is drawn in its own click-through window (`HevantiMiniButtonShadow`, `WS_EX_TRANSPARENT`), 14 px bigger on every side, kept right under the button and shown, hidden, moved and blinking with it, because a layered window catches the mouse on every pixel that is not fully transparent; sideways it fades out inside the 12 px margin to the screen edge. If the shadow window fails, it is logged once and the button goes on without it. While the floating window is open (or opening) the logo is a white X (2.6 on a 24 viewBox, about 24 px) and the button stays where it is. Opening: the window grows out of the circle for 0.26 s with the easing cubic-bezier(0.2, 0.8, 0.2, 1), the content comes in after about 0.12 s, and the logo turns a quarter and fades while the X turns in and grows from 0.6 to 1. Closing takes as long: the window shrinks into the circle from the first frame with an even ease in and out, cubic-bezier(0.4, 0, 0.6, 1), while it fades out (not the opening played backwards, which stood still and then fell into the circle in its last frames), the X turns back into the logo from the click, and the keyboard goes back to the window it came from. With "no animations and motion" (or Windows animations off) it changes at once. The window sits above the button (below it at a top corner), 8 px away, inside the work area. **Hover:** with the mouse over the circle (not over its transparent edge) the button gets a halo in 0.16 s: a soft Board Green glow that fades out over 9 px (about a sixth of the button) and a thin Green Soft ring right at its edge (the glow is lost on a dark slide, the ring on a white one), (the button itself is already solid at rest). It goes when the mouse leaves; with motion off it comes and goes at once. The window is 9 px bigger on every side for the halo (the circle does not move; the transparent part lets clicks through), which fits inside the 12 px margin to the screen edge. The button never takes the keyboard, so it has no focus ring.

### The Quick-Start Window
A small window in the middle of the screen when Hevanti opens (the name and the logo are in the title bar of the window, and not written again inside): the heading "הרצאה חדשה", the field "איזה קורס?" with a note under it ("זוהה מכותרת החלון. אפשר להחליף." with a small sparkle), three kinds of lecture as a radio group (one row divided by lines; the chosen one Green Soft with Ink and a Green ring, never a second solid green), the one solid-green action "התחלת הרצאה" (it becomes "המשך באפליקציה" for a recording, which only opens the app), and a ghost button "פתיחת האפליקציה", the same width and height as the start button (the two are a pair). Tokens as everywhere, light and night.

### Motion
Motion is rare, short and never over the lecture. It shows only what really happened (no made-up progress), it never keeps the student waiting (a press in the middle works; the one exception is the start button's check), and drawing the page again never starts it again. Nine small things move, all with the easing `cubic-bezier(0.2, 0.8, 0.2, 1)` (the same as the floating window opening) except the waiting lines, and nothing else:
- **A mark made now:** the Mark Line band is drawn over the line said just before the mark, from the right (as Hebrew is read), in 0.6 s, and the ★ pops once (scale 0.4 to 1.3 to 1). Only for a mark that arrives while the lecture runs; a saved lecture opens with the finished band. Yellow is still only the mark.
- **The selected shape slides:** the "where am I" pill of the top tabs and the Green Soft choice of a segmented group (`glideGroup`) glide to the new place in 0.28 s, instead of jumping. The glide only follows the `aria-current`, `aria-selected` or `aria-pressed` the code already sets; a group that is hidden cannot be measured and keeps its own selected look.
- **Waiting for an answer:** from the question until the first text (or an error, or a stop) the answer card shows three rounded lines in Board Green Line (92%, 78% and 55% wide, 9 px high; no words, so no counter and no "I give up in 25 seconds"), with a soft light (Board Green Soft; Night Green Shine at night) crossing them in a loop of 1.6 s, linear. It is the second loop in the app: it is short (up to about 25 seconds, up to 90 for a whole-lecture task), quiet, moves no text and is gone with the first text. The lines are `aria-hidden` and keep 3:1 against the card in both themes; the status line says "חושב" for a screen reader. With motion off the lines stay, still.
- **The check of "saved":** the check in the Green Soft chip of "ההרצאה נשמרה בהצלחה" is drawn in 0.4 s after the chip pops, a plain check, not the logo.
- **The start button answers** (quick-start window): "מתחיל..." from the press, still solid green (not faded, no spinner), then "ההרצאה מתחילה" with a check drawn in 0.35 s once the server said yes, and the window closes when the check is whole. An error or a missing model never shows a check. With motion off the window closes at once.
- **An answer gets clear** (`freshen` in `ask.js`, every ask box): the words of a new piece go from clear to full in 0.2 s each, one after the other, the whole piece within 0.4 s. Opacity only: no word moves. The full text is in the page at once, a formula is one unit, and what was already shown does not move again. A stop, an error and anything saved show at once.
- **The axis draws itself**, once when a saved lecture opens: the strip and its slides are uncovered from the right in 0.6 s (a cover in the ground colour moves away; the slide lines are never stretched), the ★ pop by their time (0.3 s each, all of them within 0.5 s), then the question bubbles get clear in 0.2 s; 1.3 s at most. The times under it are still. A touch or a key shows it whole. Not for one who came to a moment or a question, and never on home.
- **A new mark lands** on the player's axis, at its own time: the ★ pops (0.4 to 1.3 to 1, 0.5 s) and eight small yellow dots leave it and are gone in 0.45 s. In a saved lecture the bubble of an answer that was just saved pops the same way, without dots.
- **A first step that is done** gets a white check in its green circle instead of the number (it stays), drawn in 0.35 s, and the content of the next step gets clear in 0.25 s. A skipped step keeps its number.

### Named Rules
**The Finished Look Rule.** The end of every animation is the static look, so with motion off nothing is missing. Animations are written as `from`-only keyframes or inside `@media (prefers-reduced-motion: no-preference)`, and `html.a-still` ("no animations and motion" in the accessibility settings, also sent to the floating window) removes them all. A new motion needs a test in `tools/test_motion.py` for both switches.
**The Quiet Rule.** Animate `transform`, `opacity`, a background size or a stroke only; no loop except the recording dot and the waiting lines of an answer (the second, decided 24.11.2026: short, quiet, gone with the first text); nothing that moves text the student is reading.

### The Landing Page
`site/index.html` is a marketing surface, louder than the app only at its two ends: a near-black green hero with a mint action and one yellow highlight in the title, and a mint final call. Between them it is the app's world: the same cream ground, the pale green band, parts divided by lines, buttons of 12 px as in the app (the download, the video, sending the link, the bar at the bottom of a phone), 4 to 6 px on boxes that are not pressed, a video whose corners follow its frame (12 px outside, 4 px inside, 8 px between them), icons in one soft green, and yellow only for the ★. The demo of the stars has the time axis above it. "נשאר אצלך" is three columns from 900 px and one column below. The first screen of a laptop holds the title, the demo and the download. On a phone or a tablet (`hover:none`, `pointer:coarse`) the main button sends the link to the computer, since the Windows file cannot run there. It shares the logo, the two fonts, the Hebrew-first copy and the rule that the demo window never promises a price. Its colours are written in the page itself (not the app's tokens), and it is deployed to Netlify by hand.

### Logo
One mark, everywhere: a green bubble with a short tail at its lower right and the Hebrew letter ה built from rounded bars (viewBox 120; bubble `M30 8H90A24 24 0 0 1 114 32V70A24 24 0 0 1 90 94H92L100 114L68 94H30A24 24 0 0 1 6 70V32A24 24 0 0 1 30 8Z` in Board Green; the ה is one L-shaped path `M41.5 26H78.5A7.5 7.5 0 0 1 86 33.5V66.5A7.5 7.5 0 0 1 71 66.5V41H41.5A7.5 7.5 0 0 1 41.5 26Z` in Sheet white, plus a detached left leg, `rect x34 y50 w15 h24 rx7.5`, in Green Soft; the mark keeps these light-theme colours in the dark theme too, one mark in both themes). The floating button places the same mark on a solid Board Green circle, as a thin line (the bubble a 9-wide Paper stroke without fill, the ה in Paper with its left leg in Green Soft); the installer icon keeps its own file. The mark is the same in the light and the dark theme (day colours: bubble #1B6E4B, ה white, left leg #DCEBDF); on the night paper the bubble is 2.77:1, a known exception, decided 16.11.2026. The favicons and the .ico add a thin Paper outline (3 units of 108) round the bubble so it stays visible on a dark taskbar or tab strip; the page logo and the floating button have none. No second variant of the mark is made anywhere else.

## Do's and Don'ts

### Do:
- **Do** keep one solid-green action per screen and make every other action a ghost button or a text link.
- **Do** design right-to-left first: empty boxes start at the right and shortcut keys are isolated left-to-right.
- **Do** use Axis Line `#DDD7C4` (night `#2F3840`) between rows and Axis Edge for the edge of a field or a choice group.
- **Do** keep muted text at 4.5:1 or better on every surface, in both themes.
- **Do** draw icons as 2px-stroke line icons and keep the logo identical at every size.
- **Do** show a missing state with its fix: no key is the home page's "בואו נתחיל" state with "יצירת מפתח והדבקה" (and "חסר מפתח" in the top bar), "יש כרטיס NVIDIA" is a bar with an install button.

### Don't:
- **Don't** use yellow for anything but the ★ mark (the star, and the highlighter band behind a marked transcript line) .
- **Don't** nest cards, and don't mark a state with a thick side border; use a dot, a tint or an icon.
- **Don't** use emoji as icons or Secular One for body text or controls.
- **Don't** add a second logo variant or a decorative gradient.
- **Don't** use green-black or brown for the dark theme: the night is a neutral blue-grey (`#14181C`) in every window.
- **Don't** let anything compete with the transcript and the question box during a live lecture.
