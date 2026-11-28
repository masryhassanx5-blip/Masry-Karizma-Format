; Masry Karizma Format - Inno Setup script
[Setup]
AppId={{D4A8F3B2-7C1E-4E95-A6B0-2F9C5E8D1A47}
AppName=Masry Karizma Format
AppVersion=1.0
DefaultDirName={autopf}\MasryKarizmaFormat
DefaultGroupName=Masry Karizma Format
OutputDir=installer_output
OutputBaseFilename=MasryKarizmaFormat_Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName=Masry Karizma Format

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\MasryKarizmaFormat\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Masry Karizma Format"; Filename: "{app}\MasryKarizmaFormat.exe"
Name: "{group}\Uninstall Masry Karizma Format"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Masry Karizma Format"; Filename: "{app}\MasryKarizmaFormat.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MasryKarizmaFormat.exe"; Description: "Launch Masry Karizma Format"; Flags: nowait postinstall skipifsilent
