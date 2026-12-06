# Starts the API and the web app in two new PowerShell windows (Windows development).
# Usage, from the repository root:   powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
$root = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $root ".venv\Scripts\Activate.ps1"
if (-not (Test-Path $venv)) { $venv = Join-Path (Split-Path -Parent $root) ".venv\Scripts\Activate.ps1" }
$activate = if (Test-Path $venv) { "& '$venv'; " } else { "" }

Start-Process powershell -ArgumentList "-NoExit", "-Command", "$activate cd '$root\apps\api'; uvicorn app.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\apps\web'; npm run dev"
Write-Host "API  -> http://localhost:8000/api/v1/docs"
Write-Host "Web  -> http://localhost:3000   (first page load compiles for ~30 s)"
