; Inno Setup 6 script for the DoKa sales collection agent.
; Build first:  pwsh build/publish.ps1
; Then compile: iscc installer/PosAgent.iss

#define AppName "Агент сбора продаж DoKa"
#define AppVersion "1.0.0"
#define AppPublisher "Myasnaya Derevnya"
#define AppExe "PosAgent.App.exe"
#define RunValueName "MyasnayaDerevnya.PosAgent"

[Setup]
AppId={{6F1C2A54-7E4B-4C1D-9F3A-1D2E4B6A8C90}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\MyasnayaDerevnya\PosAgent
DefaultGroupName=Myasnaya Derevnya
DisableProgramGroupPage=yes
PrivilegesRequired=admin
OutputDir=..\dist
OutputBaseFilename=PosAgent-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\src\PosAgent.App\Resources\posagent.ico
UninstallDisplayIcon={app}\{#AppExe}
CloseApplications=yes
RestartApplications=no
MinVersion=10.0

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительно:"
Name: "autostart"; Description: "Запускать агент при входе в Windows (в фоне)"; GroupDescription: "Дополнительно:"; Flags: checkedonce

[Files]
Source: "..\publish\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
; Каталог данных должен быть доступен на запись обычному пользователю.
Name: "{commonappdata}\MyasnayaDerevnya\PosAgent"; Permissions: users-modify
Name: "{commonappdata}\MyasnayaDerevnya\PosAgent\logs"; Permissions: users-modify
Name: "{commonappdata}\MyasnayaDerevnya\PosAgent\diagnostics"; Permissions: users-modify

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Папка логов агента"; Filename: "{commonappdata}\MyasnayaDerevnya\PosAgent\logs"
Name: "{group}\Удалить {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKLM; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#RunValueName}"; ValueData: """{app}\{#AppExe}"" --minimized"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#AppExe}"; Parameters: "--minimized"; Description: "Запустить агент сейчас (в фоне)"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM {#AppExe} /F >nul 2>&1"; Flags: runhidden; RunOnceId: "StopAgent"

[UninstallDelete]
; Данные и логи сознательно не удаляются: история очереди нужна при переустановке.
Type: dirifempty; Name: "{commonappdata}\MyasnayaDerevnya\PosAgent\logs"
Type: dirifempty; Name: "{commonappdata}\MyasnayaDerevnya\PosAgent\diagnostics"

[Code]
function InitializeSetup(): Boolean;
begin
  Result := True;
end;
