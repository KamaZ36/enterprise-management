param(
    [string]$Runtime = 'win-x64',
    [switch]$SkipTests
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root

try {
    if (-not $SkipTests) {
        Write-Host 'Запуск тестов...' -ForegroundColor Cyan
        dotnet test tests\PosAgent.Core.Tests\PosAgent.Core.Tests.csproj -c Release --nologo
        if ($LASTEXITCODE -ne 0) {
            throw 'Тесты не прошли — публикация отменена.'
        }
    }

    Write-Host 'Публикация single-file...' -ForegroundColor Cyan
    dotnet publish src\PosAgent.App\PosAgent.App.csproj `
        -c Release `
        -r $Runtime `
        --self-contained true `
        -p:PublishSingleFile=true `
        -p:IncludeNativeLibrariesForSelfExtract=true `
        -p:EnableCompressionInSingleFile=true `
        -p:PublishTrimmed=false `
        -p:DebugType=None `
        -p:DebugSymbols=false `
        -o publish

    if ($LASTEXITCODE -ne 0) {
        throw 'Публикация завершилась ошибкой.'
    }

    Write-Host ''
    Write-Host "Готово: $root\publish" -ForegroundColor Green
    Get-ChildItem publish | Select-Object Name, @{Name = 'МБ'; Expression = { [math]::Round($_.Length / 1MB, 1) } } | Format-Table -AutoSize
}
finally {
    Pop-Location
}
