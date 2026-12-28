; ISCC.exe installer.iss   (after PyInstaller)
#define V Trim(FileRead(FileOpen("hearoglyph\version.txt")))
[Setup]
AppId={{8E1B6B0C-5B1E-4C39-9B52-3C1D7A4E9F21}
AppName=Hearoglyph
AppVersion={#V}
AppPublisher=MCVC Games
AppPublisherURL=https://mcvcgames.com/
AppCopyright=Copyright (c) 2026 Ahmet Kadir Zengin, MCVC Games
VersionInfoVersion={#V}
DefaultDirName={autopf}\Hearoglyph
DisableDirPage=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
LicenseFile=LICENSE
AppMutex=MCVCGames.Hearoglyph
SetupIconFile=assets\hearoglyph.ico
UninstallDisplayIcon={app}\Hearoglyph.exe
OutputDir=release
OutputBaseFilename=Hearoglyph-Setup-{#V}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=auto
[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"
[Messages]
en.SelectDirBrowseLabel=Choose a drive with room: the speech models (0.5 to 5.3 GB) are kept in the same folder. The optional assistant needs about 15 GB more.
tr.SelectDirBrowseLabel=Yeri olan bir sürücü seçin: konuşma modelleri de (0,5 - 5,3 GB) bu klasörde durur. İsteğe bağlı asistan yaklaşık 15 GB daha ister.
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
[Files]
Source: "dist\Hearoglyph\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\Hearoglyph"; Filename: "{app}\Hearoglyph.exe"
Name: "{autodesktop}\Hearoglyph"; Filename: "{app}\Hearoglyph.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\Hearoglyph.exe"; Description: "{cm:LaunchProgram,Hearoglyph}"; Flags: nowait postinstall skipifsilent
[CustomMessages]
en.KeepData=Also delete the speech models, your settings, and the assistant's voice, recordings and knowledge?
tr.KeepData=Konuşma modelleri, ayarların ve asistanın sesi, kayıtları ve bilgileri de silinsin mi?
[Code]
procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if (Step = usPostUninstall) and DirExists(ExpandConstant('{app}\data')) then
    if SuppressibleMsgBox(CustomMessage('KeepData'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then begin
      DelTree(ExpandConstant('{app}\data'), True, True, True);
      RemoveDir(ExpandConstant('{app}'));
    end;
end;
