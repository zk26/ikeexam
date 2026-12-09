; ============================================================
;  iKeExam考试中心 —— 学生端安装程序（Inno Setup 6）
;
;  用 build_setup.bat 一键生成 ikeexam-setup.exe：
;    · 内置 Python 运行时（未装 Python 的机器也能跑）
;    · 一键安装到目标机、桌面/开始菜单快捷方式、支持卸载
;
;  作者：小可
;  仓库：https://github.com/zk26/ikeexam
; ============================================================

#define MyAppName "iKeExam考试中心"
#define MyUninstallName "UNiKeExam考试中心"
#define MyAppVersion "2.2.16"
#define MyAppPublisher "小可"
#define MyAppURL "https://www.ikee002.top/"
#define MyAppExeName "pythonw.exe"

[Setup]
AppId={{B7C4A2D9-3F5E-4C8A-9B1D-2E6F8A0C4D5E}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
UninstallDisplayName={#MyUninstallName}
VersionInfoVersion={#MyAppVersion}
VersionInfoProductVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
; 程序文件安装到 Program Files，配置与答卷保存在当前用户目录。
; 与老师端分开，避免两端安装/卸载时覆盖同一份 runtime。
DefaultDirName={commonpf}\ikeexam-student
; 旧版本曾装到 {localappdata}\ikeexam；继续使用独立目录，避免两端互相覆盖 runtime。
; 旧共享目录中的已知配置/答卷由 [Files] 以 onlyifdoesntexist 补迁，原目录始终保留。
UsePreviousAppDir=no
DisableProgramGroupPage=yes
; 学生端窗口在任务栏/开始菜单显示的名字
OutputDir=.
OutputBaseFilename=ikeexam-setup
SetupIconFile=..\src\ikeexam\client\app.ico
UninstallDisplayIcon={app}\src\ikeexam\client\app.ico
Compression=lzma
SolidCompression=yes
Uninstallable=yes
CloseApplications=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; 显示中文界面
LicenseFile=..\LICENSE

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Messages]
WelcomeLabel1=欢迎安装 [name] —— 机房考试学生端
WelcomeLabel2=本程序将把学生端连同 Python 运行时一起安装到你的电脑。%n%n建议关闭其它程序后继续。

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："

[Files]
; v1 默认装在 {localappdata}\ikeexam。先补迁旧配置和 runtime\ikee_Exam 答卷树，
; 仅复制缺失文件，不覆盖现有内容，也不删除旧共享目录。
Source: "{localappdata}\ikeexam\client\config.json"; DestDir: "{localappdata}\ikeexam-student"; Flags: external skipifsourcedoesntexist onlyifdoesntexist
Source: "{localappdata}\ikeexam\runtime\ikee_Exam\*"; DestDir: "{localappdata}\ikeexam-student\ikee_Exam"; Flags: external recursesubdirs createallsubdirs skipifsourcedoesntexist onlyifdoesntexist
Source: "{localappdata}\ikeexam\client\ikee_Exam\*"; DestDir: "{localappdata}\ikeexam-student\ikee_Exam"; Flags: external recursesubdirs createallsubdirs skipifsourcedoesntexist onlyifdoesntexist
Source: "{localappdata}\ikeexam\ikee_Exam\*"; DestDir: "{localappdata}\ikeexam-student\ikee_Exam"; Flags: external recursesubdirs createallsubdirs skipifsourcedoesntexist onlyifdoesntexist
Source: "{localappdata}\ikeexam-student\src\ikeexam\client\config.json"; DestDir: "{localappdata}\ikeexam-student"; Flags: external skipifsourcedoesntexist onlyifdoesntexist
Source: "{localappdata}\ikeexam-student\runtime\ikee_Exam\*"; DestDir: "{localappdata}\ikeexam-student\ikee_Exam"; Flags: external recursesubdirs createallsubdirs skipifsourcedoesntexist onlyifdoesntexist

; Python 嵌入式运行时（build_setup.bat 会下载并解压到 build\runtime）
Source: "build\runtime\*"; DestDir: "{app}\runtime"; Flags: recursesubdirs ignoreversion createallsubdirs
; 统一 src 包：学生端与共享主题
Source: "build\src\ikeexam\client\*"; DestDir: "{app}\src\ikeexam\client"; Flags: recursesubdirs ignoreversion createallsubdirs
Source: "build\src\ikeexam\shared\*"; DestDir: "{app}\src\ikeexam\shared"; Flags: recursesubdirs ignoreversion createallsubdirs
Source: "build\src\ikeexam\__init__.py"; DestDir: "{app}\src\ikeexam"; Flags: ignoreversion

[Dirs]
; Program Files 由安装程序管理，普通用户无需写入权限。

[Icons]
Name: "{autoprograms}\{#MyAppName}\学生端"; Filename: "{app}\runtime\{#MyAppExeName}"; Parameters: """{app}\src\ikeexam\client\exam_client.py"""; WorkingDir: "{app}\src\ikeexam\client"; IconFilename: "{app}\src\ikeexam\client\app.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\runtime\{#MyAppExeName}"; Parameters: """{app}\src\ikeexam\client\exam_client.py"""; WorkingDir: "{app}\src\ikeexam\client"; IconFilename: "{app}\src\ikeexam\client\app.ico"; Tasks: desktopicon
Name: "{autoprograms}\{#MyAppName}\{#MyUninstallName}"; Filename: "{app}\unins000.exe"; IconFilename: "{app}\src\ikeexam\client\app.ico"

[Run]
; 安装完成后可选启动
Filename: "{app}\runtime\{#MyAppExeName}"; Parameters: """{app}\src\ikeexam\client\exam_client.py"""; WorkingDir: "{app}\src\ikeexam\client"; Description: "立即启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
var
  DeleteAllLocalData: Boolean;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Script: string;
  ScriptPath: string;
  ResultCode: Integer;
begin
  Result := '';
  if not DirExists(ExpandConstant('{app}\runtime')) then
    Exit;
  if not WizardSilent and
     (MsgBox('安装将关闭正在运行的 iKeExam考试中心。请先保存并提交当前答卷。是否继续？',
             mbConfirmation, MB_YESNO or MB_DEFBUTTON2) <> IDYES) then
  begin
    Result := '已取消安装。';
    Exit;
  end;
  Script :=
    '$ErrorActionPreference=''Stop'';' +
    '$root=$args[0];' +
    '$expected=@((Join-Path $root ''runtime\pythonw.exe''),(Join-Path $root ''runtime\python.exe'')) | ForEach-Object { [IO.Path]::GetFullPath($_).ToLowerInvariant() };' +
    '$all=@(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and ($expected -contains [IO.Path]::GetFullPath($_.ExecutablePath).ToLowerInvariant()) });' +
    'foreach($p in $all){ $proc=Get-Process -Id $p.ProcessId -ErrorAction SilentlyContinue; if($proc -and $proc.MainWindowHandle -ne 0){ [void]$proc.CloseMainWindow() } };' +
    'Start-Sleep -Seconds 2;' +
    'foreach($p in $all){ Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue };' +
    '$deadline=(Get-Date).AddSeconds(20);' +
    'do { Start-Sleep -Milliseconds 250; $all=@(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and ($expected -contains [IO.Path]::GetFullPath($_.ExecutablePath).ToLowerInvariant()) }) } while($all.Count -gt 0 -and (Get-Date) -lt $deadline);' +
    'if($all.Count -gt 0){ exit 1 }; exit 0;';
  ScriptPath := ExpandConstant('{tmp}\ikeexam-close-runtime.ps1');
  if not SaveStringToFile(ScriptPath, Script, False) then
  begin
    Result := '无法准备安装检查，请重试。';
    Exit;
  end;
  if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
              '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + ScriptPath + '" "' + ExpandConstant('{app}') + '"',
              ExpandConstant('{tmp}'), SW_HIDE, ewWaitUntilTerminated, ResultCode) then
    Result := '无法检查正在运行的程序，请关闭 iKeExam考试中心 后重试。'
  else if ResultCode <> 0 then
    Result := 'iKeExam考试中心 尚未关闭，请先保存并提交当前答卷，然后退出程序再安装。';
end;

// Inno Setup CloseApplications handles running installed applications.
// Never execute scripts from the writable application directory.

function CmdWantsDeleteAll(): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), '/DELETEALL') = 0 then
      Result := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  AppDir: string;
  ResultCode: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    DeleteAllLocalData := CmdWantsDeleteAll;
    if not UninstallSilent and not DeleteAllLocalData then
    begin
      if MsgBox('是否删除本地全部内容？' + #13#10 + #13#10 +
                '选择“是”将删除配置、考试数据、答卷、缓存和剩余文件，且无法恢复。' + #13#10 +
                '选择“否”仅卸载程序，保留本地内容。',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DeleteAllLocalData := True;
    end;
  end
  else if (CurUninstallStep = usPostUninstall) and DeleteAllLocalData then
  begin
    AppDir := RemoveBackslashUnlessRoot(ExpandConstant('{app}'));
    Exec(ExpandConstant('{sys}\cmd.exe'), '/D /C rd /s /q "' + AppDir + '"',
         '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    if (ResultCode <> 0) and DirExists(AppDir) then
      MsgBox('程序已卸载，但部分本地内容正在被占用，未能全部删除。' + #13#10 +
             '请关闭相关程序后手动删除：' + #13#10 + AppDir,
             mbError, MB_OK);
  end;
end;
