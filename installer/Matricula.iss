; Script de Inno Setup 6 para Matrícula.
;
; Requisito: haber generado antes dist\Matricula.exe con PyInstaller.
; Compilar desde la raíz del proyecto:
;     & "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\Matricula.iss
; o ejecutar installer\build.ps1, que hace todo el proceso.
;
; El instalador queda en installer\Output\Matricula-<versión>-setup.exe

#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
#define AppName "Matricula"
#define AppPublisher "Mauricio Andrés Zamora Hernández"
#define AppURL "https://github.com/ingenieria-industrial-ucr/matriculas"
#define AppExe "Matricula.exe"
#define Raiz ".."

[Setup]
; AppId identifica la aplicación entre versiones: no cambiarlo nunca.
AppId={{9960A7B4-C4F0-4B0A-AEF8-0DBB01AEE01D}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}
; Metadatos del instalador (SignPath exige nombre de producto y versión en los binarios firmados).
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
VersionInfoProductVersion={#AppVersion}
VersionInfoDescription={#AppName} - instalador
AppComments=Software de soporte de revisión de prematrículas - Universidad de Costa Rica
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Permite instalar sólo para el usuario actual si no se tienen permisos de administrador.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile={#Raiz}\LICENSE
; Ventana de aviso: proyecto en desarrollo, revisar el sitio oficial, retroalimentación.
InfoBeforeFile=aviso.txt
OutputDir=Output
OutputBaseFilename={#AppName}-{#AppVersion}-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName} {#AppVersion}

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Messages]
spanish.WizardInfoBefore=Aviso importante
spanish.InfoBeforeLabel=Lea con atención la siguiente información antes de continuar.
spanish.InfoBeforeClickLabel=Cuando esté listo para continuar con la instalación, haga clic en Siguiente.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#Raiz}\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
; Planes de estudio de ejemplo, listos para importar desde la aplicación.
Source: "{#Raiz}\plan nuevo.html"; DestDir: "{app}\planes"; Flags: ignoreversion
Source: "{#Raiz}\plan viejo.html"; DestDir: "{app}\planes"; Flags: ignoreversion
Source: "aviso.txt"; DestDir: "{app}"; DestName: "LEAME.txt"; Flags: ignoreversion
Source: "{#Raiz}\LICENSE"; DestDir: "{app}"; DestName: "LICENCIA.txt"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Planes de estudio de ejemplo"; Filename: "{app}\planes"
Name: "{group}\Léame"; Filename: "{app}\LEAME.txt"
Name: "{group}\Enviar comentarios o reportar un error"; Filename: "{#AppURL}/issues"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

; La base de datos (%USERPROFILE%\.matricula\matricula.db) NO se borra al desinstalar,
; para no perder los datos al actualizar de versión.
