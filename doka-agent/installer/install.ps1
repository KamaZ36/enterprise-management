param(
    [string]$Source = (Join-Path (Split-Path -Parent $PSScriptRoot) 'publish'),
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA 'Programs\PosAgent'),
    [switch]$MachineWide,
    [switch]$NoStart,
    [switch]$NoAutoStart
)

$ErrorActionPreference = 'Stop'

$exe = Join-Path $Source 'PosAgent.App.exe'
if (-not (Test-Path $exe)) {
    throw "Не найден $exe. Сначала выполните build/publish.ps1."
}

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)

if ($MachineWide -and -not $isAdmin) {
    throw 'Для установки в Program Files нужны права администратора. Запустите PowerShell от имени администратора.'
}

if ($MachineWide) {
    $InstallDir = Join-Path $env:ProgramFiles 'MyasnayaDerevnya\PosAgent'
}

Write-Host "Установка в $InstallDir" -ForegroundColor Cyan

# Останавливаем работающий экземпляр.
Get-Process -Name 'PosAgent.App' -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 400

New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
Copy-Item -Path (Join-Path $Source '*') -Destination $InstallDir -Recurse -Force

$dataDir = Join-Path $env:ProgramData 'MyasnayaDerevnya\PosAgent'
New-Item -ItemType Directory -Force -Path $dataDir, (Join-Path $dataDir 'logs') | Out-Null

# ACL: обычные пользователи должны писать в каталог данных.
if ($isAdmin) {
    try {
        & icacls.exe $dataDir /grant '*S-1-5-32-545:(OI)(CI)M' /T /C | Out-Null
    }
    catch {
        Write-Warning "Не удалось выставить ACL на $dataDir : $($_.Exception.Message)"
    }
}

$startMenu = Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs\Myasnaya Derevnya'
New-Item -ItemType Directory -Force -Path $startMenu | Out-Null
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $startMenu 'Агент сбора продаж DoKa.lnk'))
$shortcut.TargetPath = Join-Path $InstallDir 'PosAgent.App.exe'
$shortcut.WorkingDirectory = $InstallDir
$shortcut.IconLocation = Join-Path $InstallDir 'PosAgent.App.exe'
$shortcut.Save()
Write-Host "Ярлык: $startMenu" -ForegroundColor DarkGray

if (-not $NoAutoStart) {
    $runKey = if ($MachineWide -or $isAdmin) {
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run'
    }
    else {
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
    }

    New-Item -Path $runKey -Force | Out-Null
    Set-ItemProperty -Path $runKey -Name 'MyasnayaDerevnya.PosAgent' -Value "`"$(Join-Path $InstallDir 'PosAgent.App.exe')`" --minimized"
    Write-Host "Автозапуск зарегистрирован: $runKey" -ForegroundColor DarkGray
}

if (-not $NoStart) {
    Start-Process -FilePath (Join-Path $InstallDir 'PosAgent.App.exe') -ArgumentList '--minimized'
    Write-Host 'Агент запущен в фоне (иконка в трее).' -ForegroundColor Green
}

Write-Host ''
Write-Host 'Готово. При первом запуске откроется мастер настройки,' -ForegroundColor Green
Write-Host 'либо настройте агент через вкладку «Настройки» в окне из трея.'
