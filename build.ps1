$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$venvPython = Join-Path $PSScriptRoot ".build-venv\Scripts\python.exe"
$pyinstaller = Join-Path $PSScriptRoot ".build-venv\Scripts\pyinstaller.exe"

if (-not (Test-Path $venvPython)) {
    Write-Host "Creating clean build environment (.build-venv)..."
    python -m venv .build-venv
    & $venvPython -m pip install --upgrade pip pillow pyinstaller
}

if (Test-Path "build") { Remove-Item "build" -Recurse -Force }
if (Test-Path "dist") { Remove-Item "dist" -Recurse -Force }

Write-Host "Building standalone --onedir bundle..."
& $pyinstaller --noconfirm "DoomsdayWidget.spec"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

$zipPath = Join-Path $PSScriptRoot "dist\DoomsdayCountdownWidget-win64.zip"
Write-Host "Creating portable zip: $zipPath"
Compress-Archive -Path "dist\DoomsdayWidget\*" -DestinationPath $zipPath -Force

$isccCandidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
)
$iscc = $isccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    $cmd = Get-Command iscc -ErrorAction SilentlyContinue
    if ($cmd) { $iscc = $cmd.Source }
}

if ($iscc) {
    Write-Host "Compiling Windows installer via Inno Setup..."
    & $iscc "installer.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup build failed." }
} else {
    Write-Warning "Inno Setup 6 (ISCC.exe) not found; skipped Setup.exe build."
}

if (Test-Path "build") { Remove-Item "build" -Recurse -Force }

Get-ChildItem "dist" | Select-Object Name, Length
