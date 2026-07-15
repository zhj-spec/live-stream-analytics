.PHONY: help install run-sim run-backend run-frontend docker-up docker-down test clean

help:
	@echo "Live-Streaming E-Commerce Analytics System"
	@echo "=========================================="
	@echo "make install        - Install all dependencies"
	@echo "make run-sim        - Run data simulator"
	@echo "make run-backend    - Start backend API server"
	@echo "make run-frontend   - Start frontend dev server"
	@echo "make docker-up      - Start all services via Docker"
	@echo "make docker-down    - Stop all Docker services"
	@echo "make test           - Run all tests"
	@echo "make clean          - Clean build artifacts"

install:
	pip install -r requirements.txt
	cd frontend && npm install

run-sim:
	python -m simulator.main --rooms 20 --users 2000 --products 100 --rate 50 --no-file

run-backend:
	uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

run-frontend:
	cd frontend && npm run dev

docker-up:
	docker compose -f deploy/docker/docker-compose.dev.yml up -d

docker-down:
	docker compose -f deploy/docker/docker-compose.dev.yml down

test:
	pytest backend/tests/ -v --asyncio-mode=auto

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf frontend/dist/ data/
