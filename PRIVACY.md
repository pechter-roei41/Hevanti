# מדיניות פרטיות · Privacy policy

הבנתי (Hevanti), גרסה 2.34, 24.12.2026. תוקף: מהגרסה הזאת ועד שתתפרסם מדיניות חדשה. הגרסאות הקודמות של הדף נמצאות בהיסטוריה של המאגר.

## בקצרה

- הבנתי רץ במחשב שלך. אין לו שרת ואין חשבון משלו, והוא לא אוסף סטטיסטיקות ולא שולח נתוני שימוש לאף אחד.
- התמלול של ההרצאות, צילומי המסך של השקפים והטקסט שנקרא מהם נשמרים רק במחשב שלך, בתיקייה "הקורסים שלי".
- מידע יוצא מהמחשב רק במקרים שמפורטים כאן. החשוב שבהם: אחרי שהזנת מפתח Gemini או חיברת מנוי, שאלות ושקפים נשלחים ל-Google או לחברה של המנוי.
- האחריות לבדוק אם מותר לך להקליט את ההרצאה (ראו "תנאי שימוש").

## מה נשמר, ואיפה

| מה | איפה | הערות |
| --- | --- | --- |
| תמלולים, צילומי מסך של שקפים, הטקסט שנקרא מהם, שאלות ותשובות | `Documents\הבנתי\הקורסים שלי` (אפשר לשנות) | אם התיקייה בתוך OneDrive או Google Drive, שירות הענן מעתיק אותה לחשבון שלך שם, כולל התמונות. |
| ההגדרות, ומפתח Gemini | `%LOCALAPPDATA%\Hevanti\settings.json` | המפתח מוצפן עם Windows DPAPI (רק החשבון שלך ב-Windows יכול לפענח). אם אי אפשר להצפין, הוא לא נשמר. |
| מודלי התמלול | `%LOCALAPPDATA%\Hevanti\models` | בגרסאות קודמות: `C:\Users\Public\whisper_models`. |
| יומן שגיאות | `System\error_log.txt` בתיקיית ההתקנה | בלי מפתחות ובלי חלק הכתובת שאחרי הסימן ? של קישור. מוגבל לכ-1MB. |
| רישום שימוש של שאלות ל-Gemini | `%LOCALAPPDATA%\Hevanti\tokens.jsonl` | ספירה בלבד (מתי ובאיזה מודל, כמה), בלי תוכן השאלות. |
| הקלטות שהורדו מקישור | `%LOCALAPPDATA%\Hevanti\videos` | |
| קול מהרצאה שהמחשב לא הספיק לתמלל בזמן אמת | `%LOCALAPPDATA%\Hevanti\kept-audio` | זמני: מתומלל אחרי סוף ההרצאה ונמחק מיד אחרי זה. לא נשלח לשום מקום. |
| פרופילי דפדפן של החלון הצף וחלון ההתחלה המהירה | `%LOCALAPPDATA%\Hevanti` | |

הבנתי מקשיב לצליל של הרמקולים של המחשב בלבד (לא למיקרופון), ומצלם את המסך רק כשהוא רץ ובאזור שבחרת. ברירת המחדל היא כל המסך הראשי, ולכן כדאי לבחור חלון אחד או חלק מהמסך. חלונות של כלי AI ושל הבנתי נצבעים באפור כדי שתשובה לא תישמר כשקף.

## מה נשלח החוצה, ולמי

| מתי | מה נשלח, ולמי |
| --- | --- |
| שאלה ("תשובה כאן", או Enter בחלון הצף), ויש לך מפתח Gemini | השאלה, התמלול של הדקות האחרונות, השקף שעל המסך והטקסט של שקפים קודמים נשלחים ל-Google (`generativelanguage.googleapis.com`), עם המפתח שלך. במשימה על הרצאה שלמה (סיכום, מבחן) נשלח התמלול שלה. |
| **אחרי שהזנת מפתח Gemini או חיברת מנוי, בלי לחיצה** | "קריאת נוסחאות וכתב יד" פועלת מעצמה: כל תמונת שקף שנשמרה ואינה טקסט מודפס ברור נשלחת ל-Google, או לחברה של המנוי (Anthropic או OpenAI) כשבחרת לענות דרך המנוי. אפשר לכבות בהגדרות ← "התאמת התשובות" ← "קריאת נוסחאות וכתב יד". בשקף יכולים להופיע פנים ושמות של משתתפים בשיחת וידאו, והם נשלחים כמו שהם. |
| בדיקת מודלים זמינים (פעם ביום, עם מפתח) | בקשה ל-Google עם המפתח, כדי לבחור איזה מודל עונה היום. בלי תוכן. |
| כשלוחצים "הורדה" של מודל העברית, או בהרצאה הראשונה באנגלית | מודל התמלול יורד מ-Hugging Face (`huggingface.co`). לא נשלח מידע עליך. |
| בהתקנה | Python, חבילות הפייתון וקובץ ההתקנה של Tesseract יורדים מ-python.org, מ-PyPI (`pypi.org`) וממאגרי GitHub, ונבדקים לפי טביעה (SHA-256) לפני השימוש. |
| פתיחת הקלטה מקישור | הקובץ יורד מהכתובת שנתת. אפשר שרכיב ההורדה `yt-dlp` יותקן או יתעדכן מ-PyPI. סרטוני YouTube לא מורדים: הם מתנגנים בנגן הרשמי של YouTube בתוך האפליקציה, שטוען סקריפטים מ-YouTube ופועל לפי התנאים שלו. |
| התקנת התמיכה בכרטיס מסך של NVIDIA (כפתור בדף הבית, או `install_gpu`) | ספריות NVIDIA (cuBLAS ו-cuDNN) יורדות מ-PyPI, ונבדקות לפי טביעה (SHA-256). |
| בכל הפעלה, אלא אם כיבית | בקשה ל-GitHub (`api.github.com`) כדי לדעת מהי הגרסה האחרונה. לא נשלח מידע עליך. |
| שאלה, כשבחרת לענות דרך המנוי שלך (Claude או ChatGPT) | אותו תוכן כמו לשאלה ל-Gemini (בלי תמונת השקף) עובר לתוכנה של המנוי במחשב שלך (Claude Code או Codex), והיא שולחת אותו לחברה שלה (Anthropic או OpenAI) עם החשבון שלך, לפי התנאים של המנוי. הבנתי מפעיל אותה בלי כלים ובלי שמירת שיחה. גם קריאת נוסחאות וכתב יד מהשקפים עוברת אז דרך המנוי (ראו השורה "אחרי שהזנת מפתח Gemini או חיברת מנוי"). |
| העתקת התמלולים לענן, רק אם הפעלת אותה בגרסה קודמת (מכבים בהגדרות ← פרטיות) | התמלולים נכתבים לתיקיית Google Drive או OneDrive במחשב שלך, והשירות מסנכרן אותם לפי התנאים שלו. |
| אפליקציית AI (Claude, ChatGPT, Gemini CLI) שקוראת את ההרצאות, רק אם חיברת אותה בגרסה קודמת (מנתקים בהגדרות ← פרטיות) | האפליקציה קוראת הרצאות רק כשמבקשים ממנה, ומה שהיא קוראת עובר לחברה שלה. |
| "דיווח על תקלה" | לא נשלח כלום. הבנתי רק מציג טקסט להעתקה (בלי מפתח, בלי תמלולים), ושולחים בעצמכם. |

Google עשויה להשתמש במה שנשלח ל-Gemini לפי התנאים שלה. **במפתח חינמי היא עשויה להשתמש בו כדי לשפר את המוצרים שלה**, ולכן לא כדאי לשלוח חומר רגיש. האתר של הבנתי (לא האפליקציה) מגיש את הגופן בעצמו, ולכן ביקור בו לא שולח בקשה ל-Google. האתר מאוחסן ב-Netlify, ששרת האתרים שלה רואה את כתובת ה-IP של המבקרים, כמו בכל אתר.

## השרת המקומי

כדי שהחלונות של הבנתי ידברו עם התוכנה, הוא מפעיל שרת קטן על `127.0.0.1` בלבד. הדפים וכל מה שהם מציגים (תמלולים, תמונות) ניתנים רק לדפדפן שנפתח מהבנתי עצמו (הוא מקבל סוד שמשתנה בכל הפעלה), והפקודות דורשות את הסוד וכותרת מיוחדת. כך אתר בדפדפן שלך או משתמש אחר במחשב משותף לא יכולים לקרוא את ההרצאות שלך או להפעיל את התוכנה. תוכנה שרצה תחת אותו משתמש Windows שלך יכולה למצוא את הסוד בקובץ בתיקיית המשתמש, כמו שהיא יכולה לקרוא כל קובץ שלך. חריג אחד: הסימנייה של Panopto רצה בלשונית של האתר, שאין בה את הסוד, ולכן כתובת אחת (`/send`) פתוחה בלעדיו. היא יכולה רק להציע קישור להקלטה: הבנתי שואל אותך אם להוסיף אותו ואומרת שהוא הגיע מקישור, שום דבר לא מתחיל בלי אישור שלך, היא לא מחזירה שום מידע, ומקבלת לכל היותר קישור אחד ב-15 שניות.

## מחיקה והסרה

- למחוק הרצאה שלמה: בתפריט ההרצאה. היא נשלחת לסל המחזור של Windows. למחוק רק צילומי מסך: הם נמחקים לצמיתות, בלי סל. עותק בענן יכול להישאר שם (ב-OneDrive עד 30 יום).
- הסרת הבנתי מ-Windows (הגדרות, אפליקציות) מוחקת את התוכנה, את ההגדרות עם המפתח ואת מודלי התמלול. **ההרצאות שלך לא נמחקות** אף פעם בעדכון או בהסרה.
- מה שנשאר אחרי ההסרה בתיקיית `%LOCALAPPDATA%\Hevanti` (הקלטות שהורדו, תיקיית קריאת הטקסט) אפשר למחוק ידנית.
- המפתח של Gemini: אפשר למחוק אותו בהגדרות, והוא נמחק יחד עם כל העותקים שלו. את המפתח עצמו אפשר לבטל באתר של Google.

## פרטים של אנשים אחרים

בהרצאה ובשקפים יכולים להופיע המרצה, סטודנטים ואנשים אחרים. הבנתי שומר אותם רק במחשב שלך. אחרי שהזנת מפתח Gemini או חיברת מנוי, שקפים נשלחים ל-Google או לחברה של המנוי, כמפורט למעלה. אל תפיצו הקלטות, תמלולים או שקפים.

## ילדים

הבנתי נועד לסטודנטים באוניברסיטאות ובמכללות ואינו מיועד לילדים.

## שינויים ויצירת קשר

שינוי במדיניות יפורסם בדף הזה וב-`System\VERSION.txt` של הגרסה שבה הוא נכנס. שאלות, בקשות, או דיווח על בעיית פרטיות: <hevanti.support@gmail.com> או [issue](https://github.com/pechter-roei41/hevanti/issues).

---

## In English

Hevanti (version 2.34, 24 Dec 2026) runs on your computer. It has no server and no account of its own, collects no statistics and sends no usage data.

**Kept on your computer:** transcripts, slide pictures and the text read from them (in `Documents\הבנתי`); the settings and your Gemini key (encrypted with Windows DPAPI); the speech models; an error log without keys; a count of questions to Gemini without their content; on a computer too slow for the lecture, the sound it could not transcribe in time, until it is transcribed after the lecture (then deleted). If the lectures folder sits inside OneDrive or Google Drive, that service copies it to your account.

**Sent to others:** (1) If you saved a Gemini key (with a connected Claude or ChatGPT subscription, the same without the slide's picture goes to its company instead, and so do the slides read for formulas and handwriting): your question, the last minutes of the transcript, the current slide and the text of earlier slides go to Google when you ask; and, without a click, slide pictures that are not clear printed text go to Google for formula and handwriting reading (can be turned off in Settings). Slides can show other people's faces and names. On the free tier Google may use this to improve its products. (2) A daily check of which Gemini models answer (with the key, no content). (3) Download of the speech model from Hugging Face, of Python and packages from python.org and PyPI, of Tesseract from GitHub (checked by SHA-256), and of yt-dlp and NVIDIA libraries from PyPI when needed. (4) On start, a request to GitHub for the latest version (can be turned off). (5) Recordings from links are downloaded from the address you give; YouTube plays in YouTube's own player under its terms and is never downloaded. (6) If you connected a Claude or ChatGPT subscription and chose it for answers: the same question and transcript (without the slide picture) go through the company's own program on your computer (Claude Code or Codex) to Anthropic or OpenAI with your account, and so does the reading of formulas and handwriting on slides. (7) The cloud copy, and AI apps that read the lectures: only if you turned them on in an earlier version (turn them off in Settings, the privacy tab). "Report a problem" sends nothing: it only shows text you copy.

**Local server:** it listens on `127.0.0.1` only; pages and everything they show are given only to a browser opened by Hevanti (a secret that changes every run), so other sites and other Windows users cannot read your lectures. A program that runs as you (the same Windows user) can find the secret in a file in your user folder, the same way it can read your own files. One exception: the Panopto bookmark runs in the site's own tab, which has no secret, so one address (`/send`) is open without it. It can only offer a recording link: Hevanti asks you, says it came from a link, starts nothing until you agree, shows nothing back, and takes at most one link every 15 seconds.

**Deleting:** uninstalling removes the program, the settings with the key and the models; your lectures are never deleted by an update or an uninstall. Contact: hevanti.support@gmail.com.
