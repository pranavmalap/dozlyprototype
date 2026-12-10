.PHONY: up down seed demo-check logs

up:
	docker compose up -d --build

down:
	docker compose down

# Puts the demo back to its starting state (wipes the prototype schemas).
seed:
	docker compose exec api python -m app.seed

# Walks the demo against the running stack, then resets it.
demo-check:
	python tests/end-to-end/demo_flow.py --base http://localhost:5173/api
	docker compose exec api python -m app.seed

logs:
	docker compose logs -f api
