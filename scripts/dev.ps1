param([ValidateSet("up","down","test","migrate","smoke","logs","validate-data","seed","check-data","reindex","evaluate")][string]$Action="up")
$ErrorActionPreference="Stop"
Set-Location (Join-Path $PSScriptRoot "..")
function dc { docker compose @args; if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed: $LASTEXITCODE" } }
switch ($Action) {
 "validate-data" { dc exec -T api python -m app.ingestion.load validate }
 "seed" { dc exec -T api python -m app.ingestion.load seed }
 "check-data" { dc exec -T api python -m app.ingestion.load check }
 "reindex" { dc exec -T api python -m app.retrieval.index all }
 "evaluate" { dc exec -T api python -m app.shipment.evaluate; dc exec -T api python -m app.recommendation.evaluate run; dc exec -T api python -m app.retrieval.evaluate; dc exec -T api python -m app.graphrag.evaluate adversarial; dc exec -T api python -m app.graphrag.evaluate fallback }
 "up" { if (!(Test-Path .env)) { Copy-Item .env.example .env }; dc up --build -d --wait --wait-timeout 600 }
 "down" { dc down }
 "test" { dc exec -T api python -m pytest -q; dc exec -T frontend npm test; dc exec -T frontend npm run typecheck }
 "migrate" { dc exec -T api alembic upgrade head }
 "logs" { dc logs -f }
 "smoke" { dc ps; $h=Invoke-RestMethod http://localhost:8000/health; if ($h.status -ne "ok") { throw "Health failed" }; $h | ConvertTo-Json; dc exec -T api python -c "from app.workers.tasks import ping; assert ping.delay().get(timeout=20)=='pong'; print('Worker round trip passed')"; Invoke-WebRequest -UseBasicParsing http://localhost:3000 | Select-Object StatusCode }
}
