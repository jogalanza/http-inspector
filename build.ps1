<#
 Builds the Windows desktop app: UI -> backend.exe (PyInstaller) -> installer + portable exe (electron-builder).
 Output: desktop\dist\http-inspector-setup-<version>.exe and http-inspector-<version>-portable.exe
 Run from the repo root:  .\build.ps1   (add -SkipWeb / -SkipBackend to reuse earlier steps)
#>
param([switch]$SkipWeb, [switch]$SkipBackend)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$py = if (Test-Path '.venv\Scripts\python.exe') { '.venv\Scripts\python.exe' } else { 'python' }

if (-not $SkipWeb) {
  Push-Location web; npm ci; if ($LASTEXITCODE) { throw 'npm ci (web) failed' }
  npm run build; if ($LASTEXITCODE) { throw 'UI build failed' }; Pop-Location
}
if (-not $SkipBackend) {
  & $py -m pip install -q -r requirements-build.txt; if ($LASTEXITCODE) { throw 'pip install failed' }
  & $py -m PyInstaller --noconfirm --clean --onedir --name backend --console `
    --distpath build\pyinstaller --workpath build\pyinstaller-work --specpath build `
    --paths . --collect-all mitmproxy --collect-all mitmproxy_rs --collect-all mitmproxy_windows `
    --hidden-import dashboard --hidden-import capture --hidden-import store backend.py
  if ($LASTEXITCODE) { throw 'PyInstaller failed' }
}
Push-Location desktop; npm ci; if ($LASTEXITCODE) { throw 'npm ci (desktop) failed' }
npm run dist; if ($LASTEXITCODE) { throw 'electron-builder failed' }; Pop-Location
Get-ChildItem desktop\dist\*.exe | ForEach-Object { '{0}  {1:N1} MB' -f $_.Name, ($_.Length / 1MB) }
