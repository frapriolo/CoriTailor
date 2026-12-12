; Installer di CoriTailor per Windows (Inno Setup 6). Compilato da build_windows.ps1:
;   iscc /DAppVersion=2.x.y /DSourceDir=..\..\dist\CoriTailor CoriTailor.iss
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\..\dist\CoriTailor"
#endif

[Setup]
AppId={{8C5B7E2A-4D1F-4C8B-9E3A-C0817A11C0D1}
AppName=Cori//Tailor
AppVersion={#AppVersion}
AppVerName=S.U.C.A. Project: Cori//Tailor {#AppVersion}
AppPublisher=S.U.C.A. Project
DefaultDirName={localappdata}\Programs\CoriTailor
DefaultGroupName=CoriTailor
DisableProgramGroupPage=yes
; installazione solo per l'utente: niente richiesta di permessi da amministratore
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\..\release
OutputBaseFilename=CoriTailor-Windows-Setup
SetupIconFile=CoriTailor.ico
UninstallDisplayIcon={app}\CoriTailor.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "Crea un'icona sul desktop"; GroupDescription: "Icone:"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\CoriTailor"; Filename: "{app}\CoriTailor.exe"
Name: "{autodesktop}\CoriTailor"; Filename: "{app}\CoriTailor.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\CoriTailor.exe"; Description: "Avvia CoriTailor"; Flags: nowait postinstall skipifsilent

[Messages]
it.WelcomeLabel2=Questo installerà Cori//Tailor {#AppVersion} di S.U.C.A. Project: da una voce sola a un coro intero.%n%nIl motore delle voci IA (facoltativo, alcuni GB) si installa dopo, dall'app, solo se scegli "Coro IA".
