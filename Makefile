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
	@echo "Not implemented until evaluation phase"; exit 1
.PHONY: validate-data check-data
validate-data:
	docker compose exec -T api python -m app.ingestion.load validate
seed:
	docker compose exec -T api python -m app.ingestion.load seed
check-data:
	docker compose exec -T api python -m app.ingestion.load check
