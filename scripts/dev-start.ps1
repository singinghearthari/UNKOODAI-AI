<#
.SYNOPSIS
    UNKOODA AI — Local Development Launcher (FastAPI + Next.js)
.DESCRIPTION
    Starts the Python FastAPI + Google ADK backend (:8000) and the Next.js
    Caregiver Portal (:3000) cleanly with clear endpoint URLs.
#>

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$WebDir = Join-Path $RepoRoot "web_nextjs"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$VenvUvicorn = Join-Path $BackendDir ".venv\Scripts\uvicorn.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Backend virtualenv not found at $VenvPython. Run 'python -m venv .venv && .\.venv\Scripts\pip install -r requirements.txt' in backend/."
    exit 1
}

if (-not (Test-Path (Join-Path $WebDir "node_modules"))) {
    Write-Error "Frontend node_modules missing in $WebDir. Run 'npm install' inside web_nextjs/."
    exit 1
}

Write-Host ""
Write-Host "==============================================================" -ForegroundColor Cyan
Write-Host "  UNKOODA AI — 'With You' in Every Dose" -ForegroundColor Green
Write-Host "  Starting FastAPI + Google ADK Backend & Next.js Web Portal" -ForegroundColor Cyan
Write-Host "==============================================================" -ForegroundColor Cyan
Write-Host "  Caregiver Web Portal : http://localhost:3000" -ForegroundColor White
Write-Host "  Backend REST API     : http://localhost:8000" -ForegroundColor White
Write-Host "  Backend Swagger Docs : http://localhost:8000/docs" -ForegroundColor White
Write-Host "  Backend Health Probe : http://localhost:8000/health" -ForegroundColor White
Write-Host "  Live Triage WS       : ws://localhost:8000/ws/v1/live-triage" -ForegroundColor White
Write-Host "==============================================================" -ForegroundColor Cyan
Write-Host "Press Ctrl+C to stop both services." -ForegroundColor Yellow
Write-Host ""

$backendProc = Start-Process -FilePath $VenvUvicorn `
    -ArgumentList "app.main:app", "--reload", "--host", "0.0.0.0", "--port", "8000" `
    -WorkingDirectory $BackendDir `
    -PassThru `
    -NoNewWindow

$npmCmd = (Get-Command npm.cmd -ErrorAction SilentlyContinue)
$npmExe = if ($npmCmd) { $npmCmd.Source } else { "npm" }

$webProc = Start-Process -FilePath $npmExe `
    -ArgumentList "run", "dev", "--", "--port", "3000" `
    -WorkingDirectory $WebDir `
    -PassThru `
    -NoNewWindow

try {
    while (-not $backendProc.HasExited -and -not $webProc.HasExited) {
        Start-Sleep -Seconds 1
    }
}
finally {
    Write-Host "`nStopping UNKOODA AI dev processes..." -ForegroundColor Yellow
    if ($backendProc -and -not $backendProc.HasExited) {
        Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    }
    if ($webProc -and -not $webProc.HasExited) {
        Stop-Process -Id $webProc.Id -Force -ErrorAction SilentlyContinue
    }
}
