<#
.SYNOPSIS  Builds (if needed) and starts http inspector. Ports are dynamic: it prefers 8765 (dashboard) and 8080 (proxy)
           and silently picks free ones if other apps use them. The real URL is printed and opened.
.PARAMETER Rebuild       Force reinstall of dependencies and a fresh UI build.
.PARAMETER NoBrowser     Do not open the dashboard in the browser.
.PARAMETER SystemProxy   Turn the Windows system proxy on at startup (restored on exit).
.PARAMETER LocalCapture  Capture only these processes at the OS level, bypassing proxy settings (e.g. myhost.exe,other.exe). Needs administrator.
.PARAMETER Restart       Stop an already-running instance of this app and start a fresh one.
.PARAMETER Stop          Stop a running instance of this app and exit.
.PARAMETER Restore       Restore the Windows system proxy saved by a previous run and exit.
.PARAMETER Dev           Also run the Vite dev server (hot reload) on http://127.0.0.1:5173.
#>
param(
    [switch]$Rebuild, [switch]$NoBrowser, [switch]$SystemProxy, [switch]$Restore, [switch]$Dev, [switch]$Restart, [switch]$Stop,
    [string[]]$LocalCapture
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$web = Join-Path $PSScriptRoot 'web'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$runtimeFile = Join-Path $PSScriptRoot 'runtime.json'

function Step($m) { Write-Host "==> $m" -ForegroundColor Cyan }
function Need($cmd, $hint) { if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { throw "$cmd not found. $hint" } }
function Restore-Proxy { if (Test-Path $python) { & $python dashboard.py --restore-proxy 2>$null } }
# Kill a process tree. A process that is already gone is fine: do nothing and never leave a failing exit code behind.
function Stop-Tree($id) {
    if (-not $id) { return }
    if (Get-Process -Id $id -ErrorAction SilentlyContinue) {
        try { taskkill /PID $id /T /F *> $null } catch {}
    }
    $global:LASTEXITCODE = 0
}
function IsOurs($proc) { $proc -and $proc.CommandLine -and $proc.CommandLine -like "*$PSScriptRoot*" }

if ($Restore) { Restore-Proxy; Write-Host 'System proxy restored.'; return }

# ---- is an instance already running? (new style: runtime.json; old style: our processes on 8080/8765)
function Get-Running {
    if (Test-Path $runtimeFile) {
        try {
            $info = Get-Content $runtimeFile -Raw | ConvertFrom-Json
            $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($info.pid)" -ErrorAction SilentlyContinue
            if ($p -and (IsOurs $p)) { return @{ Url = $info.url; Pids = @($info.pid) } }
        } catch {}
        Remove-Item $runtimeFile -ErrorAction SilentlyContinue          # stale
    }
    $legacy = foreach ($port in 8080, 8765) {
        Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue | ForEach-Object {
            $pr = Get-CimInstance Win32_Process -Filter "ProcessId=$($_.OwningProcess)"
            if (IsOurs $pr) { $pr }
        }
    }
    if ($legacy) { return @{ Url = 'http://127.0.0.1:8765'; Pids = @($legacy | ForEach-Object { $_.ProcessId } | Select-Object -Unique) } }
    return $null
}
function Stop-Running($r) {
    foreach ($id in $r.Pids) {
        $pr = Get-CimInstance Win32_Process -Filter "ProcessId=$id" -ErrorAction SilentlyContinue
        $par = if ($pr) { Get-CimInstance Win32_Process -Filter "ProcessId=$($pr.ParentProcessId)" -ErrorAction SilentlyContinue }
        $target = if (IsOurs $par) { $par.ProcessId } else { $id }          # venv launcher + real python pair
        Stop-Tree $target
        Stop-Tree $id
    }
    Remove-Item $runtimeFile -ErrorAction SilentlyContinue
    Restore-Proxy
}

$running = Get-Running
if ($running) {
    if ($Restart -or $Stop) {
        Step 'Stopping the running instance'
        Stop-Running $running
        Start-Sleep -Milliseconds 800
        if ($Stop) { Write-Host 'Stopped.'; return }
    } else {
        Write-Host "http inspector is already running: $($running.Url)" -ForegroundColor Yellow
        Write-Host 'Use  .\start.ps1 -Restart  to restart it, or  -Stop  to stop it.' -ForegroundColor DarkGray
        if (-not $NoBrowser) { Start-Process $running.Url }
        return
    }
} elseif ($Stop) { Write-Host 'Not running.'; return }

# ---- prerequisites
Need 'node' 'Install Node.js 20+ from https://nodejs.org'
Need 'npm'  'Install Node.js 20+ from https://nodejs.org'
if (-not (Test-Path $python)) {
    Need 'py' 'Install Python 3.11+ for Windows (includes the py launcher).'
    Step 'Creating Python virtual environment'
    py -3 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment' }
}

# ---- python deps (reinstall only when requirements.txt changed)
$reqStamp = Join-Path $PSScriptRoot '.venv\.requirements.sha'
$reqHash = (Get-FileHash requirements.txt).Hash
if ($Rebuild -or -not (Test-Path $reqStamp) -or (Get-Content $reqStamp) -ne $reqHash) {
    Step 'Installing Python dependencies'
    & $python -m pip install --disable-pip-version-check -q -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed' }
    Set-Content $reqStamp $reqHash
}

# ---- web UI (install + build only when needed)
$pkgStamp = Join-Path $web 'node_modules\.package.sha'
$pkgHash = (Get-FileHash (Join-Path $web 'package.json')).Hash
if ($Rebuild -or -not (Test-Path (Join-Path $web 'node_modules')) -or -not (Test-Path $pkgStamp) -or (Get-Content $pkgStamp) -ne $pkgHash) {
    Step 'Installing UI dependencies (npm)'
    Push-Location $web
    try { npm install --no-audit --no-fund; if ($LASTEXITCODE -ne 0) { throw 'npm install failed' } } finally { Pop-Location }
    Set-Content $pkgStamp $pkgHash
}
$dist = Join-Path $web 'dist\index.html'
$newest = Get-ChildItem (Join-Path $web 'src'), (Join-Path $web 'index.html'), (Join-Path $web 'vite.config.js') -Recurse -File |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($Rebuild -or -not (Test-Path $dist) -or $newest.LastWriteTime -gt (Get-Item $dist).LastWriteTime) {
    Step 'Building UI'
    Push-Location $web
    try { npm run build; if ($LASTEXITCODE -ne 0) { throw 'UI build failed' } } finally { Pop-Location }
}

# ---- run (single backend process: proxy + dashboard; exits and restores the system proxy if this shell dies)
$env:INSPECTOR_DB = Join-Path $PSScriptRoot 'captures.db'
$env:INSPECTOR_RUNTIME = $runtimeFile
$env:INSPECTOR_PARENT_PID = $PID
$backendArgs = @('backend.py')
if ($LocalCapture) { $backendArgs += @('--local', ($LocalCapture -join ',')) }
Remove-Item $runtimeFile -ErrorAction SilentlyContinue

$backend = $null; $vite = $null
try {
    Step 'Starting'
    $backend = Start-Process -FilePath $python -ArgumentList $backendArgs -PassThru -NoNewWindow -WorkingDirectory $PSScriptRoot
    $info = $null
    $deadline = (Get-Date).AddSeconds(40)
    while (-not $info) {
        if ($backend.HasExited) { throw 'The backend exited during startup (see output above).' }
        if ((Get-Date) -gt $deadline) { throw 'The backend did not report ready within 40 seconds.' }
        if (Test-Path $runtimeFile) { try { $info = Get-Content $runtimeFile -Raw | ConvertFrom-Json } catch {} }
        if (-not $info) { Start-Sleep -Milliseconds 250 }
    }
    $url = $info.url
    if ($Dev) {
        Step 'Starting Vite dev server'
        $env:INSPECTOR_PORT = $info.dashboard_port
        $vite = Start-Process -FilePath 'npm.cmd' -ArgumentList @('run', 'dev', '--', '--host', '127.0.0.1') -PassThru -NoNewWindow -WorkingDirectory $web
        $url = 'http://127.0.0.1:5173'
    }
    Write-Host ''
    Write-Host "  Dashboard : $url" -ForegroundColor Green
    Write-Host "  Proxy     : $(if ($LocalCapture) { 'local capture of ' + ($LocalCapture -join ', ') } else { '127.0.0.1:' + $info.proxy_port })" -ForegroundColor Green
    if ($info.dashboard_port -ne 8765 -or ($info.proxy_port -and $info.proxy_port -ne 8080)) {
        Write-Host '  (a default port was busy, so a free one was chosen)' -ForegroundColor DarkGray
    }
    Write-Host '  Ctrl+C to stop (system proxy is restored automatically).' -ForegroundColor DarkGray
    Write-Host ''
    if ($SystemProxy) {
        Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:$($info.dashboard_port)/api/system-proxy" -Headers @{ 'X-Inspector' = '1' } -ContentType 'application/json' -Body '{"enabled":true}' | Out-Null
    }
    if (-not $NoBrowser) { Start-Process $url }
    $backend.WaitForExit()
}
finally {
    Step 'Stopping'
    foreach ($p in @($backend, $vite)) { if ($p) { Stop-Tree $p.Id } }
    Remove-Item $runtimeFile -ErrorAction SilentlyContinue
    Restore-Proxy
}
