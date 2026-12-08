.PHONY: up down logs test clean ps
up:
	docker compose up --build -d
ps:
	docker compose ps
logs:
	docker compose logs -f worker api catalog access
down:
	docker compose down
test:
	PYTHONPATH=src python -m pytest -q
clean:
	docker compose down -v
