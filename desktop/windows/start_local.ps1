param(
    [switch]$NoCoedit,
    [switch]$NoTray,
    [switch]$OpenBrowser
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"
$TrayExe = Join-Path $PSScriptRoot "WriteFlow_v21.exe"
if (!(Test-Path $TrayExe)) {
    $TrayExe = Join-Path $PSScriptRoot "WriteFlow_v20.exe"
}
if (!(Test-Path $TrayExe)) {
    $TrayExe = Join-Path $PSScriptRoot "WriteFlow_v19.exe"
}
if (!(Test-Path $TrayExe)) {
    $TrayExe = Join-Path $PSScriptRoot "WriteFlow.exe"
}

if (!(Test-Path $PythonExe)) {
    Write-Error "Backend virtual environment not found at $PythonExe"
    exit 1
}

if (-not $NoCoedit) {
    $coeditUp = $false
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8765/health" -TimeoutSec 1
        if ($resp.status -eq "ok") { $coeditUp = $true }
    } catch {}
    if (-not $coeditUp) {
        Write-Host "Starting local CoEdIT server on http://127.0.0.1:8765 ..."
        Start-Process -FilePath $PythonExe -ArgumentList "`"$(Join-Path $PSScriptRoot 'coedit_server.py')`"" -WorkingDirectory $RepoRoot -WindowStyle Hidden
    } else {
        Write-Host "Local CoEdIT server already running on http://127.0.0.1:8765"
    }
}

$backendUp = $false
try {
    $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8001/health" -TimeoutSec 1
    if ($resp.status -eq "ok") { $backendUp = $true }
} catch {}

if (-not $backendUp) {
    Write-Host "Starting local WriteFlow Web + API server on http://127.0.0.1:8001 ..."
    $env:COEDIT_URL = "http://127.0.0.1:8765/rewrite"
    Start-Process -FilePath $PythonExe -ArgumentList "-m uvicorn app.main:app --host 127.0.0.1 --port 8001" -WorkingDirectory $BackendDir -WindowStyle Minimized
} else {
    Write-Host "Local WriteFlow Web + API server already running on http://127.0.0.1:8001"
}

if (-not $NoTray -and (Test-Path $TrayExe)) {
    Write-Host "Launching Windows Tray assistant: $TrayExe"
    Start-Process -FilePath $TrayExe -WorkingDirectory $PSScriptRoot
}

if ($OpenBrowser) {
    Start-Process "http://127.0.0.1:8001/"
}

Write-Host ""
Write-Host "WriteFlow Local Stack:"
Write-Host "  Web App + API : http://127.0.0.1:8001/"
Write-Host "  CoEdIT Server : http://127.0.0.1:8765/health"
Write-Host "  Windows Tray  : $TrayExe"
