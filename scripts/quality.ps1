$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = Join-Path $root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Create the backend virtualenv first: python -m venv backend/.venv"
}

Write-Host "Frontend lint, types, format, tests, and build"
Set-Location (Join-Path $root "apps\web")
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run format:check
npm.cmd test
npm.cmd run build

Set-Location $root
Write-Host "Backend lint, format, and tests"
& $python -m ruff check backend/src backend/tests
& $python -m ruff format --check backend/src backend/tests
& $python -m pytest backend/tests tests/contracts
