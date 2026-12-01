.PHONY: up down test migrate seed eval smoke
up:
	docker compose up --build -d --wait
down:
	docker compose down
test:
	docker compose exec -T api python -m pytest -q
	docker compose exec -T frontend npm test
migrate:
	docker compose exec -T api alembic upgrade head
smoke:
	docker compose exec -T api python -c "from app.workers.tasks import ping; assert ping.delay().get(timeout=20)=='pong'"
eval:
	docker compose exec -T api python -m app.shipment.evaluate
	docker compose exec -T api python -m app.recommendation.evaluate run
	docker compose exec -T api python -m app.retrieval.evaluate
	docker compose exec -T api python -m app.graphrag.evaluate adversarial
	docker compose exec -T api python -m app.graphrag.evaluate fallback
reindex:
	docker compose exec -T api python -m app.retrieval.index all
.PHONY: validate-data check-data
validate-data:
	docker compose exec -T api python -m app.ingestion.load validate
seed:
	docker compose exec -T api python -m app.ingestion.load seed
check-data:
	docker compose exec -T api python -m app.ingestion.load check
