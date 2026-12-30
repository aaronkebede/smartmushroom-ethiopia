.PHONY: help setup dev build start test backup sim-live sim-alert sim-offline docker-up docker-down

PYTHON := backend/.venv/bin/python3
PYTEST := backend/.venv/bin/pytest
PORT   ?= 8000

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

setup: ## Create Python venv and install backend + frontend dependencies
	python3 -m venv backend/.venv
	backend/.venv/bin/pip install --upgrade pip
	backend/.venv/bin/pip install -r backend/requirements.txt
	cd frontend && npm ci

build: ## Type-check and build production React bundle into frontend/dist
	cd frontend && npm run build

start: ## Build if needed and serve API + web dashboard on PORT (default 8000)
	PORT=$(PORT) ./scripts/start.sh

dev-api: ## Run FastAPI backend with hot-reload on port 8000
	backend/.venv/bin/uvicorn app.main:app --app-dir backend --reload --host 0.0.0.0 --port 8000

dev-ui: ## Run Vite React dev server on port 5173 (proxies /api to :8000)
	cd frontend && npm run dev

test: ## Run backend pytest suite and frontend production build check
	PYTHONPATH=backend $(PYTEST) backend/tests/test_api.py -v
	cd frontend && npm run build

backup: ## Back up SQLite (or PostgreSQL if DATABASE_URL is postgres*)
	./scripts/backup.sh

sim-live: ## Send one simulated normal ESP32 reading to localhost
	python3 iot/simulator.py --server http://127.0.0.1:$(PORT) --unit ESP32-ECUSTA-01 --key sme_demo_ecusta_room_01_key --once

sim-alert: ## Send one simulated fruiting-threshold anomaly to trigger alerts
	python3 iot/simulator.py --server http://127.0.0.1:$(PORT) --unit ESP32-ECUSTA-01 --key sme_demo_ecusta_room_01_key --once --anomaly

sim-offline: ## Simulate Wi-Fi outage buffering 8 readings locally, then batch-sync
	python3 iot/simulator.py --server http://127.0.0.1:$(PORT) --unit ESP32-DORE-01 --key sme_demo_dore_room_01_key --offline-burst 8

docker-up: ## Launch PostgreSQL 16 + Mosquitto MQTT + API/Web stack
	docker compose up --build -d

docker-down: ## Stop Docker Compose stack
	docker compose down
