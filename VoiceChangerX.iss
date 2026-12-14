; Inno Setup script: turns dist\VoiceChangerX (built from VoiceChangerX.spec)
; into one installer, dist\VoiceChangerX-Setup.exe.

[Setup]
; AppId stays the same forever, so new versions install over old ones.
AppId={{1A9ADCF6-7D2D-4D1F-A459-D57F28A5FE31}
AppName=Voice Changer X
AppVersion=0.2.0
AppPublisher=XYRRU
DefaultDirName={autopf}\Voice Changer X
DisableProgramGroupPage=yes
; admin rights: needed for Program Files and the firewall rule
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=src\voice_changer_x\logo.ico
UninstallDisplayIcon={app}\VoiceChangerX.exe
OutputDir=dist
OutputBaseFilename=VoiceChangerX-Setup
WizardStyle=modern

[Tasks]
Name: desktopicon; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; On an update, clear the old version's files first, so none it no longer
; uses are left behind
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\VoiceChangerX\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "LICENSE"; DestDir: "{app}"

[Icons]
Name: "{autoprograms}\Voice Changer X"; Filename: "{app}\VoiceChangerX.exe"
Name: "{autodesktop}\Voice Changer X"; Filename: "{app}\VoiceChangerX.exe"; Tasks: desktopicon

[Run]
; Windows lets programs send data out by default, so block this one from the
; internet. Delete first so reinstalling doesn't add a second copy of the rule.
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Voice Changer X: no internet"""; Flags: runhidden
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Voice Changer X: no internet"" dir=out action=block program=""{app}\VoiceChangerX.exe"" enable=yes"; Flags: runhidden
Filename: "{app}\VoiceChangerX.exe"; Description: "{cm:LaunchProgram,Voice Changer X}"; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Voice Changer X: no internet"""; Flags: runhidden; RunOnceId: "DeleteFirewallRule"
