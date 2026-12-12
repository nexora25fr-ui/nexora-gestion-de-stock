; NEXORA - Gestion de stock : installateur Windows (Inno Setup 6, gratuit : jrsoftware.org).
; Fabriqué par Fabriquer_installateur.bat (ou automatiquement par GitHub). Fichier enregistré en UTF-8 avec BOM.
#define Version "1.1.0"

; Le programme doit etre fabrique AVANT l'installateur (Construire_exe.bat cree le dossier dist\NEXORA-Stock).
#if !FileExists(AddBackslash(SourcePath) + "dist\NEXORA-Stock\NEXORA-Stock.exe")
  #error Le programme n'est pas encore fabrique (dist\NEXORA-Stock\NEXORA-Stock.exe introuvable). Fermez Inno Setup et double-cliquez sur Fabriquer_installateur.bat : il fabrique le programme PUIS l'installateur.
#endif

[Setup]
AppId={{5B0E2C7A-4F1D-4B8E-9C3A-7D2E1F6A9B40}
AppName=NEXORA - Gestion de stock
AppVersion={#Version}
AppVerName=NEXORA - Gestion de stock {#Version}
AppPublisher=NEXORA
DefaultDirName={autopf}\NEXORA Stock
DefaultGroupName=NEXORA Stock
DisableProgramGroupPage=yes
OutputDir=installateur
OutputBaseFilename=Installer_NEXORA_Stock_{#Version}
SetupIconFile=nexora_stock.ico
UninstallDisplayIcon={app}\NEXORA-Stock.exe
UninstallDisplayName=NEXORA - Gestion de stock
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "bureau"; Description: "Créer une icône sur le Bureau"; GroupDescription: "Raccourcis :"

[Files]
Source: "dist\NEXORA-Stock\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "manuel_utilisation.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "Manuel_utilisation_NEXORA_Stock.pdf"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\NEXORA Stock"; Filename: "{app}\NEXORA-Stock.exe"
Name: "{autoprograms}\Manuel d'utilisation NEXORA Stock"; Filename: "{app}\Manuel_utilisation_NEXORA_Stock.pdf"
Name: "{autoprograms}\NEXORA Stock - Démonstration"; Filename: "{app}\NEXORA-Stock.exe"; Parameters: "--demo"; Comment: "Quincaillerie fictive pour découvrir le logiciel (vos données ne sont pas touchées)"
Name: "{autodesktop}\NEXORA Stock"; Filename: "{app}\NEXORA-Stock.exe"; Tasks: bureau

[Run]
Filename: "{app}\NEXORA-Stock.exe"; Description: "Lancer NEXORA Stock"; Flags: postinstall nowait skipifsilent
