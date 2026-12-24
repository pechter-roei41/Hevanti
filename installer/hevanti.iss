; Hevanti (הבנתי) - the Windows installer: Hevanti-Setup.exe - (c) 2026 Hevanti. MIT License, see LICENSE
; One file, no admin, nothing else to install: Hevanti's own Python with every package already inside.
; Installs for this user only (%LOCALAPPDATA%\Programs\Hevanti), so Windows does not ask for an administrator.
; The lectures are kept in Documents\הבנתי (not in the program's folder), so an update or uninstall never touches them.
; Built by .github/workflows/release.yml:  iscc /DAppVersion=2.34 /DSrc=<build folder> installer\hevanti.iss

#ifndef AppVersion
  #define AppVersion "2.34"
#endif
#ifndef Src
  #define Src "..\build\app"
#endif

[Setup]
AppId={{6B0E2A4C-9F3D-4E21-A7C5-48D1E2B0C9A1}
AppName=הבנתי (Hevanti)
AppVersion={#AppVersion}
MinVersion=10.0
AppPublisher=Hevanti
; the file information of Hevanti-Setup.exe: the same product name in every build, the version of the program
VersionInfoProductName=Hevanti
VersionInfoProductVersion={#AppVersion}
VersionInfoVersion={#AppVersion}.0.0
VersionInfoCompany=Hevanti
VersionInfoDescription=Hevanti Setup
VersionInfoCopyright=(c) 2026 Hevanti. MIT License
AppPublisherURL=https://github.com/pechter-roei41/hevanti
AppSupportURL=https://github.com/pechter-roei41/hevanti/issues
DefaultDirName={localappdata}\Programs\Hevanti
DefaultGroupName=הבנתי
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=Hevanti-Setup
OutputDir=..\dist
SetupIconFile={#Src}\hevanti.ico
UninstallDisplayIcon={app}\hevanti.ico
UninstallDisplayName=הבנתי (Hevanti)
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; made by tools/build_setup_dir.py from System/LICENSE.txt, PRIVACY.md and TERMS.md: headings and bold instead of Markdown signs, English from left to right
LicenseFile={#Src}\LICENSE.rtf
InfoBeforeFile={#Src}\PRIVACY.rtf
CloseApplications=yes
; Hebrew is the default: do not pick the language from the Windows UI language (an English Windows would get English)
LanguageDetectionMethod=none
UsePreviousLanguage=no

[Languages]
Name: "he"; MessagesFile: "compiler:Languages\Hebrew.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Messages]
he.LicenseLabel3=זה הרישיון של הבנתי: קוד פתוח, רישיון MIT. קודם הסבר קצר בעברית, ואחריו הנוסח המחייב באנגלית. כדי להמשיך צריך להסכים לו.
; the model is downloaded after the files are copied, so Inno Setup does not count it
he.DiskSpaceMBLabel=דרושים לפחות [mb] MB של שטח פנוי, ועוד כ-1.6GB למודל התמלול (במסך הבא אפשר לבחור להוריד אותו אחר כך).
en.DiskSpaceMBLabel=At least [mb] MB of free disk space is required, and about 1.6GB more for the transcription model (on the next page you can choose to download it later).

[CustomMessages]
he.OcrTask=קריאת הטקסט שעל השקפים (Tesseract, חינם - Windows יבקש אישור פעם אחת)
en.OcrTask=Read the text on the slides (Tesseract, free - Windows asks for permission once)
he.DesktopTask=קיצור דרך בשולחן העבודה
en.DesktopTask=A shortcut on the desktop
he.UpdatesTask=בדיקה אוטומטית של גרסה חדשה בכל הפעלה (בקשה ל-GitHub, בלי מידע עליך)
en.UpdatesTask=Check for a new version when Hevanti starts (a request to GitHub, nothing about you is sent)
he.ModelTask=להוריד עכשיו את מודל התמלול בעברית (כ-1.6GB, פעם אחת; בלעדיו הבנתי יוריד אותו כשייפתח)
en.ModelTask=Download the Hebrew transcription model now (about 1.6GB, once; otherwise Hevanti downloads it when it opens)
he.ModelStatus=מוריד את מודל התמלול בעברית (כ-1.6GB). ההתקדמות בחלון השחור; זה יכול לקחת כמה דקות.
en.ModelStatus=Downloading the Hebrew transcription model (about 1.6GB). The progress is in the black window; it can take a few minutes.
he.RunNow=לפתוח את הבנתי עכשיו
en.RunNow=Open Hevanti now

[Tasks]
Name: "desktop"; Description: "{cm:DesktopTask}"
Name: "ocr"; Description: "{cm:OcrTask}"
Name: "updates"; Description: "{cm:UpdatesTask}"
Name: "model"; Description: "{cm:ModelTask}"

[Files]
Source: "{#Src}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; an older version's program files (never the lectures: they are in Documents\הבנתי)
Type: filesandordirs; Name: "{app}\System\Program\__pycache__"
; until 2.34 the policy the installer shows was this file (now PRIVACY.rtf)
Type: files; Name: "{app}\PRIVACY.txt"

[Icons]
Name: "{userprograms}\הבנתי"; Filename: "{app}\python\python.exe"; Parameters: """{app}\System\Program\live_transcribe.py"" --app"; WorkingDir: "{app}"; IconFilename: "{app}\hevanti.ico"; Flags: runminimized
Name: "{userdesktop}\הבנתי"; Filename: "{app}\python\python.exe"; Parameters: """{app}\System\Program\live_transcribe.py"" --app"; WorkingDir: "{app}"; IconFilename: "{app}\hevanti.ico"; Flags: runminimized; Tasks: desktop

[Run]
; the update check: the box of the installer decides (it can be changed later in Hevanti: Settings, Privacy)
Filename: "{app}\python\python.exe"; Parameters: """{app}\System\Program\live_transcribe.py"" --set-update-check off"; Flags: runhidden waituntilterminated; Tasks: not updates
Filename: "{app}\python\python.exe"; Parameters: """{app}\System\Program\live_transcribe.py"" --set-update-check on"; Flags: runhidden waituntilterminated; Tasks: updates
Filename: "{app}\System\install_ocr.bat"; Parameters: "nopause"; Flags: runhidden waituntilterminated; Tasks: ocr
; the Hebrew model (16.12.2026): in a window of its own with the progress (a silent install skips it: the first launch downloads it)
Filename: "{app}\python\python.exe"; Parameters: """{app}\System\Program\live_transcribe.py"" --download-models"; WorkingDir: "{app}"; StatusMsg: "{cm:ModelStatus}"; Flags: waituntilterminated skipifsilent; Tasks: model
Filename: "{app}\python\python.exe"; Parameters: """{app}\System\Program\live_transcribe.py"" --app"; WorkingDir: "{app}"; Description: "{cm:RunNow}"; Flags: postinstall nowait runminimized skipifsilent

[UninstallRun]
; take Hevanti out of Claude / ChatGPT / Gemini's settings, so they don't look for a program that is gone
Filename: "{app}\python\python.exe"; Parameters: """{app}\System\Program\live_transcribe.py"" --disconnect-ai"; Flags: runhidden waituntilterminated; RunOnceId: "DisconnectAI"

[UninstallDelete]
; the settings with the Gemini key (encrypted) and every copy of them (.bak, .corrupt, .tmp), and the models check
Type: files; Name: "{localappdata}\Hevanti\settings.json*"
Type: files; Name: "{localappdata}\Hevanti\gemini_models.json"
; the speech models (about 1.6GB each; since 2.21 in the student's own folder)
Type: filesandordirs; Name: "{localappdata}\Hevanti\models"
; the browser profiles of the small window and the quick-start window, the usage count and the file of the running tool
Type: filesandordirs; Name: "{localappdata}\Hevanti\mini-profile"
Type: filesandordirs; Name: "{localappdata}\Hevanti\quick-profile"
Type: files; Name: "{localappdata}\Hevanti\tokens.jsonl"
Type: files; Name: "{localappdata}\Hevanti\app.json"
; sound of lectures kept to transcribe after the lecture (a slow computer; deleted once transcribed)
Type: filesandordirs; Name: "{localappdata}\Hevanti\kept-audio"
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\System"

[Code]
// Hevanti left running (its server, a model download, a transcription) is a python.exe without a window, which
// CloseApplications cannot always close: its files stay locked, Inno replaces them only after a reboot and so asks
// the student to restart the computer. Stop every process that runs from this folder's own Python before copying.
// (Only processes whose path is inside {app}\python: any other Python on the computer is not touched.)
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Py, Cmd: String;
  Code: Integer;
begin
  Result := '';
  Py := ExpandConstant('{app}\python\');
  if not DirExists(Py) then Exit;   // a first install: nothing of ours is running
  StringChangeEx(Py, '''', '''''', True);
  Cmd := '-NoProfile -NonInteractive -Command "Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and '
       + '$_.ExecutablePath.StartsWith(''' + Py + ''', [StringComparison]::OrdinalIgnoreCase) } | '
       + 'ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Start-Sleep -Milliseconds 800"';
  Exec('powershell.exe', Cmd, '', SW_HIDE, ewWaitUntilTerminated, Code);
end;
