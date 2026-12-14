# PropDocs launcher.
#   Docker (default, production-like):  powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1
#   Reset demo data in Docker:          powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1 -Reset
#   Local dev without Docker:           powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1 -Local
param([switch]$Local, [switch]$Reset, [switch]$SkipInstall)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

if ($Reset) {
    Push-Location $Root
    docker compose run --rm -e PDR_FORCE_RESEED=1 bootstrap
    Pop-Location
    Write-Host "Demo data reset. Open http://localhost:8081 to start the walkthrough."
    exit 0
}

if (-not $Local) {
    Push-Location $Root
    docker compose up -d --build --remove-orphans
    docker compose ps
    Pop-Location
    Write-Host ""
    Write-Host "Website : http://localhost:8080/"
    Write-Host "Admin   : http://localhost:8081/"
    Write-Host "API docs: http://localhost:8000/docs"
    Write-Host "Search  : http://localhost:8100/docs"
    exit 0
}

# Local mode: SQLite, SQL search (no search service), every service as a local process. Same code, no containers.
if (-not $SkipInstall) {
    python -m pip install -q -r (Join-Path $Root "requirements-dev.txt")
    Push-Location $Root; npm install --no-audit --no-fund; Pop-Location
}
Push-Location $Root; python -m propdocs_engine.cli.reset_demo; Pop-Location

Start-Process -WorkingDirectory $Root -FilePath "python" -ArgumentList "-m", "uvicorn", "propdocs_api.main:APP", "--host", "127.0.0.1", "--port", "8000"
Start-Process -WorkingDirectory $Root -FilePath "python" -ArgumentList "-m", "propdocs_engine"
Start-Process -WorkingDirectory $Root -FilePath "npm.cmd" -ArgumentList "run", "dev:website"
Start-Process -WorkingDirectory $Root -FilePath "npm.cmd" -ArgumentList "run", "dev:admin"

Write-Host ""
Write-Host "Website : http://127.0.0.1:5173/"
Write-Host "Admin   : http://127.0.0.1:5174/"
Write-Host "API docs: http://127.0.0.1:8000/docs"
