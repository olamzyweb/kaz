# Builds the Windows program folder dist\KAZ AI\ (KAZ.exe, kaz-ai.exe, _internal\), and with -Installer also
# dist\KAZ-AI-Setup-<version>.exe (Inno Setup 6).
# Needs: the project venv with the windows, stt, tts, remote and build extras, and `npm install` done in ui\.
param([switch]$Installer)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)

if (-not (Test-Path "ui\node_modules\electron\dist\electron.exe")) { throw "The HUD's Electron is missing: run npm install in ui\ first." }
if (-not (Test-Path ".venv\Scripts\pyinstaller.exe")) { throw "PyInstaller is missing: .venv\Scripts\pip install -e .[build]" }

& .venv\Scripts\pyinstaller.exe --noconfirm --clean --log-level WARN --distpath dist --workpath build packaging\kaz.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed ($LASTEXITCODE)." }
$size = (Get-ChildItem "dist\KAZ AI" -Recurse -File | Measure-Object Length -Sum).Sum / 1MB
"Built dist\KAZ AI ({0:N0} MB)" -f $size

if ($Installer) {
    $iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $iscc) { throw "Inno Setup 6 is missing: winget install JRSoftware.InnoSetup" }
    $version = [regex]::Match((Get-Content pyproject.toml -Raw), '(?m)^version\s*=\s*"([^"]+)"').Groups[1].Value
    & $iscc /Q "/DAppVersion=$version" packaging\kaz.iss
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed ($LASTEXITCODE)." }
    "Built dist\KAZ-AI-Setup-$version.exe ({0:N0} MB)" -f ((Get-Item "dist\KAZ-AI-Setup-$version.exe").Length / 1MB)
}
