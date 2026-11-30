<#
.SYNOPSIS
  Starts the Personal Knowledge Agent locally (no Docker): API on :8100, UI on :3100.
.EXAMPLE
  .\start-local.ps1            # start (builds the UI the first time)
  .\start-local.ps1 -Rebuild   # rebuild the UI first (after frontend changes)
#>
param(
    [switch]$Rebuild,
    [int]$ApiPort = 8100,
    [int]$UiPort = 3100
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$python = Join-Path $backend ".venv\Scripts\python.exe"

function Test-Port([int]$port) {
    [bool](Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
}

function Wait-Url([string]$url, [int]$seconds) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        try { Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 5 | Out-Null; return $true } catch { Start-Sleep 3 }
    }
    return $false
}

if (-not (Test-Path $python)) { throw "Backend virtualenv missing. See README 'Local development (without Docker)'." }
if (-not (Test-Path (Join-Path $backend ".env"))) { throw "backend\.env missing. See README 'Local development (without Docker)'." }
if (-not (Test-Path (Join-Path $frontend "node_modules"))) { throw "Run 'npm install' in the frontend folder first." }

if (Test-Port $ApiPort) {
    Write-Host "API already running on port $ApiPort"
} else {
    Write-Host "Starting API on port $ApiPort (a new window opens; startup takes ~1-2 minutes while the embedding model loads)..."
    Start-Process powershell -WorkingDirectory $backend -ArgumentList @(
        "-NoExit", "-Command",
        "`$host.UI.RawUI.WindowTitle = 'PKA API :$ApiPort'; & '$python' -m uvicorn app.main:app --host 127.0.0.1 --port $ApiPort --log-level warning"
    )
}

if (Test-Port $UiPort) {
    Write-Host "UI already running on port $UiPort"
} else {
    if ($Rebuild -or -not (Test-Path (Join-Path $frontend ".next\BUILD_ID"))) {
        Write-Host "Building the UI (the API address is fixed at build time)..."
        Push-Location $frontend
        try {
            $env:NEXT_PUBLIC_API_URL = "http://localhost:$ApiPort"
            npm run build
            if ($LASTEXITCODE -ne 0) { throw "UI build failed" }
        } finally { Pop-Location }
    }
    Write-Host "Starting UI on port $UiPort (a new window opens)..."
    Start-Process powershell -WorkingDirectory $frontend -ArgumentList @(
        "-NoExit", "-Command",
        "`$host.UI.RawUI.WindowTitle = 'PKA UI :$UiPort'; npx next start -p $UiPort"
    )
}

Write-Host "Waiting for the API to become ready..."
if (-not (Wait-Url "http://localhost:$ApiPort/api/v1/health/live" 300)) {
    throw "API did not start within 5 minutes; check the 'PKA API' window for errors."
}
if (-not (Wait-Url "http://localhost:$UiPort" 120)) {
    throw "UI did not start; check the 'PKA UI' window for errors."
}
Write-Host ""
Write-Host "Personal Knowledge Agent is running:"
Write-Host "  App:      http://localhost:$UiPort   (sign in on the Settings page)"
Write-Host "  API docs: http://localhost:$ApiPort/docs"
Write-Host "Stop it with .\stop-local.ps1 or by closing the two PKA windows."
Start-Process "http://localhost:$UiPort"
