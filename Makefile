.PHONY: up down test train logs verify
up:
	docker compose up --build -d
down:
	docker compose down
test:
	docker compose run --rm --no-deps api python -m pytest -q
train:
	docker compose exec api python -m scripts.train_runtime
logs:
	docker compose logs --tail=100
verify:
	docker compose ps
	curl -fsS http://localhost:8000/health
	curl -fsS http://localhost:8000/ready
