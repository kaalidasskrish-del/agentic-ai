# SoftwareTestPilot local stack helper (Windows PowerShell).
# Starts Docker dependencies if needed and prints commands for API, worker, and web.
param(
    [switch]$DockerOnly,
    [int]$ApiPort = 8001
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".env")) {
    Write-Host "Missing .env — copy .env.example and set change-me values." -ForegroundColor Red
    exit 1
}

function Test-PortListening([int]$Port) {
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

Write-Host "== Docker infrastructure ==" -ForegroundColor Cyan
docker compose ps
if (-not (docker compose ps --status running 2>$null | Select-String "postgres")) {
    Write-Host "Starting compose services..."
    docker compose up -d postgres temporal silo silo-init temporal-ui
}

Write-Host "== Migration hint ==" -ForegroundColor Cyan
Write-Host "  py -3.12 -m alembic upgrade head"

if ($DockerOnly) { exit 0 }

if (Test-PortListening $ApiPort) {
    Write-Host "Port $ApiPort is in use. Verify it is THIS repo's API:" -ForegroundColor Yellow
    try {
        $meta = Invoke-RestMethod "http://127.0.0.1:$ApiPort/api/v1/meta" -TimeoutSec 3
        Write-Host "  meta.platform_phase = $($meta.platform_phase)" -ForegroundColor Green
    } catch {
        Write-Host "  /api/v1/meta failed — stop stale API and restart current build." -ForegroundColor Red
    }
} else {
    Write-Host "API not listening on $ApiPort" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "== Run in separate terminals ==" -ForegroundColor Cyan
Write-Host "  py -3.12 -m uvicorn softwaretestpilot_api.main:app --host 127.0.0.1 --port $ApiPort"
Write-Host "  py -3.12 -m softwaretestpilot_workers.main"
Write-Host "  npm run dev:web"
Write-Host ""
Write-Host "Web UI: http://localhost:5173"
Write-Host "API docs: http://127.0.0.1:$ApiPort/api/docs"
Write-Host "Health: http://127.0.0.1:$ApiPort/api/v1/health"