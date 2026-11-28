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
seed eval:
	@echo "Not implemented in Phase 1"; exit 1
