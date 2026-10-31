; Inno Setup script for the Araucaria Windows installer.
;
; Wraps the PyInstaller --onedir output (dist\Araucaria\) into a single
; Araucaria-Windows-Setup.exe. Build it AFTER `python build.py` with:
;
;     ISCC.exe /DAppVersion=1.0.0 installer\xrd_pro.iss
;
; The CI workflow does exactly that on tag builds (see build.yml).
;
; Per-user install by default (no administrator rights, %LOCALAPPDATA%\Programs):
; the Windows build writes xrd_pro_*.log next to the executable, which would
; fail under C:\Program Files for a standard user. A user with admin rights can
; still choose "install for all users" in the first dialog, at which point
; the log files go to the install folder and need Modify rights there.
;
; The installer is NOT code-signed, so SmartScreen warns on first run just as
; it does for the bare .exe.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "Araucaria"
#define AppExe  "Araucaria.exe"

[Setup]
; Never change this GUID: it is how upgrades find the previous installation.
AppId={{6D0B7E52-3C1A-4B8E-9F57-2A4C81E0D9B3}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=LCCEM
AppPublisherURL=https://github.com/ffurlanf/araucaria
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Araucaria-Windows-Setup
SetupIconFile=..\xrd_icon.ico
UninstallDisplayIcon={app}\{#AppExe}
LicenseFile=..\LICENSE
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
; An instance running during an upgrade would keep files locked.
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Araucaria\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Logs written beside the executable at run time are not in the install manifest.
Type: files; Name: "{app}\xrd_pro_*.log"
