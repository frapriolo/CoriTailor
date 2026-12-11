# Crea CoriTailor.exe (cartella), l'installer CoriTailor-Windows-Setup.exe e lo zip portatile.
# Uso (PowerShell, nella cartella del progetto):  powershell -ExecutionPolicy Bypass -File packaging\windows\build_windows.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\..")
$Version = (python -c "import coritailor;print(coritailor.__version__)").Trim()
Write-Host "== CoriTailor $Version per Windows"

# 1) uv incluso nell'app: il motore IA si installa senza Python di sistema
Remove-Item -Recurse -Force build_assets -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force build_assets\bin | Out-Null
Invoke-WebRequest "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip" -OutFile build_assets\uv.zip
Expand-Archive build_assets\uv.zip -DestinationPath build_assets\uvzip -Force
Copy-Item (Get-ChildItem build_assets\uvzip -Recurse -Filter uv.exe | Select-Object -First 1).FullName build_assets\bin\uv.exe
& build_assets\bin\uv.exe --version

# 2) l'app
Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue
python -m PyInstaller --noconfirm --clean CoriTailor.spec
if (-not (Test-Path dist\CoriTailor\CoriTailor.exe)) { throw "CoriTailor.exe non creato" }

# 3) installer (Inno Setup) e zip portatile
New-Item -ItemType Directory -Force release | Out-Null
$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
  foreach ($p in @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe")) {
    if (Test-Path $p) { $iscc = $p; break }
  }
}
if (-not $iscc) {
  choco install innosetup -y --no-progress | Out-Null
  $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
}
& $iscc "/DAppVersion=$Version" "/DSourceDir=..\..\dist\CoriTailor" packaging\windows\CoriTailor.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup non riuscito" }
Compress-Archive -Path dist\CoriTailor -DestinationPath release\CoriTailor-Windows-portatile.zip -Force
Get-ChildItem release | Format-Table Name, Length
