# Milestone 1 verification (run from repo root)
#   .\backend\scripts\verify_m1.ps1

$ErrorActionPreference = "Stop"
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")

Write-Host "==> Starting Postgres + Redis..."
Set-Location $repoRoot
docker compose up -d postgres redis

Write-Host "==> Installing deps + migrations..."
Set-Location (Join-Path $repoRoot "backend")
if (-not (Test-Path ".venv")) { python -m venv .venv }
& .\.venv\Scripts\pip install -q -r requirements.txt
& .\.venv\Scripts\alembic upgrade head

Write-Host "==> Running tests..."
& .\.venv\Scripts\pytest tests/ -v

Write-Host "`nM1 verified. Start API:"
Write-Host "  cd backend; .\.venv\Scripts\uvicorn app.main:app --reload"
