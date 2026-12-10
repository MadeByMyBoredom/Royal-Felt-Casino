[Setup]
AppId={{8E7A4C2B-9F31-4D8A-B612-7C91E3A54F10}
AppName=Royal Felt Casino
AppVersion=1.0.0
AppPublisher=DjMatyolat
DefaultDirName={autopf}\Royal Felt Casino
DefaultGroupName=Royal Felt Casino
AllowNoIcons=yes
OutputDir=installer_output
OutputBaseFilename=RoyalFeltCasino_Setup
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\RoyalFeltCasino\RoyalFeltCasino.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\RoyalFeltCasino\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Royal Felt Casino"; Filename: "{app}\RoyalFeltCasino.exe"
Name: "{group}\Uninstall Royal Felt Casino"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Royal Felt Casino"; Filename: "{app}\RoyalFeltCasino.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\RoyalFeltCasino.exe"; Description: "{cm:LaunchProgram,Royal Felt Casino}"; Flags: nowait postinstall skipifsilent