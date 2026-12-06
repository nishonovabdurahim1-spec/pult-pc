[Setup]
AppName=Pult
AppVersion=0.1.0
DefaultDirName={autopf}\Pult
DefaultGroupName=Pult
OutputBaseFilename=Pult-Setup
Compression=lzma
SolidCompression=yes
PrivilegesRequired=admin
SetupIconFile=pult.ico
UninstallDisplayIcon={app}\Pult.exe
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "autostart"; Description: "Windows bilan birga ishga tushirish"
Name: "desktopicon"; Description: "Ish stolida yorliq yaratish"; Flags: unchecked

[Files]
Source: "dist\Pult.exe"; DestDir: "{app}"
Source: "platform-tools\*"; DestDir: "{app}\platform-tools"; Flags: recursesubdirs

[Icons]
Name: "{group}\Pult"; Filename: "{app}\Pult.exe"
Name: "{autodesktop}\Pult"; Filename: "{app}\Pult.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Pult"; ValueData: """{app}\Pult.exe"""; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Pult"" dir=in action=allow program=""{app}\Pult.exe"" enable=yes profile=private"; Flags: runhidden
Filename: "{app}\Pult.exe"; Description: "Pult'ni hozir ishga tushirish"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Pult"""; Flags: runhidden
