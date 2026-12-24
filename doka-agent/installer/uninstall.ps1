param(
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA 'Programs\PosAgent'),
    [switch]$RemoveData
)

$ErrorActionPreference = 'Stop'

Get-Process -Name 'PosAgent.App' -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 400

foreach ($key in @(
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run',
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run')) {
    try {
        Remove-ItemProperty -Path $key -Name 'MyasnayaDerevnya.PosAgent' -ErrorAction SilentlyContinue
    }
    catch {
        Write-Warning "Не удалось удалить автозапуск из $key (нужны права администратора)."
    }
}

$startMenu = Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs\Myasnaya Derevnya'
Remove-Item -Path $startMenu -Recurse -Force -ErrorAction SilentlyContinue

if (Test-Path $InstallDir) {
    Remove-Item -Path $InstallDir -Recurse -Force
    Write-Host "Удалено: $InstallDir"
}

if ($RemoveData) {
    $dataDir = Join-Path $env:ProgramData 'MyasnayaDerevnya\PosAgent'
    if (Test-Path $dataDir) {
        Remove-Item -Path $dataDir -Recurse -Force
        Write-Host "Удалены данные и логи: $dataDir"
    }
}
else {
    Write-Host 'Данные и логи сохранены в %ProgramData%\MyasnayaDerevnya\PosAgent'
}
