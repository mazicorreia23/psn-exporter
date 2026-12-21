# Builds dist\psn-exporter.exe and dist\psn-exporter-windows.zip.
# Run from this folder: powershell -ExecutionPolicy Bypass -File build_exe.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$python = ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { py -m venv .venv }

& $python -m pip install --disable-pip-version-check -q -r requirements.txt pyinstaller
if ($LASTEXITCODE) { throw "pip install failed" }

& $python -m PyInstaller --noconfirm --clean --onefile --console --name psn-exporter `
    --distpath dist --workpath build --specpath build main.py
if ($LASTEXITCODE) { throw "PyInstaller failed" }

$package = "build\package"
Remove-Item $package -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory $package | Out-Null
Copy-Item dist\psn-exporter.exe, .env.example $package
@"
psn-exporter - export a PSN account's trophies and play time to JSON and an HTML page

1. Double-click psn-exporter.exe.
2. Paste your NPSSO token and press Enter (it stays hidden while you paste).
   How to get it: https://github.com/mazicorreia23/psn-exporter#-getting-the-npsso-token
3. Type the Online ID of the account to export and press Enter.

The JSON file and the HTML page are saved in the "exports" folder, next to
psn-exporter.exe. Double-click the .html file to see the games in your browser.

Optional: rename .env.example to .env and paste your token after "NPSSO_TOKEN="
so you are not asked for it every time. Never share that file.

If Windows shows "Windows protected your PC", click "More info" and then "Run anyway".
"@ | Set-Content "$package\README.txt" -Encoding utf8

Compress-Archive "$package\*" dist\psn-exporter-windows.zip -Force
Write-Host "Done: dist\psn-exporter.exe and dist\psn-exporter-windows.zip"
