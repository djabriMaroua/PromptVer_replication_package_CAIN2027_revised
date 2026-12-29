.PHONY: install install-dev test lint format clean docker-build docker-up docker-down docs

install:
	pip install -e .

install-dev:
	pip install -e ".[dev]"

test:
	pytest tests/ -v

test-cov:
	pytest tests/ -v --cov=config --cov=core --cov=interfaces --cov=modules --cov=ml --cov=services --cov=domain --cov=infrastructure --cov-report=html

lint:
	ruff check .

format:
	ruff format .

clean:
	rm -rf build dist *.egg-info .pytest_cache .coverage htmlcov
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

docker-build:
	docker build -t prompt-versioning-tool .

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

docs:
	@echo "See docs/ for markdown documentation."

hooks:
	python -m interfaces.cli.main install-hooks
