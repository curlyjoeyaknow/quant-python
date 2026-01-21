.PHONY: help install install-dev test test-coverage lint format type-check clean

help:
	@echo "QuantBot Lab - Development Commands"
	@echo ""
	@echo "install          Install package in production mode"
	@echo "install-dev      Install package with dev dependencies"
	@echo "test             Run all tests"
	@echo "test-coverage    Run tests with coverage report"
	@echo "lint             Run linting checks (ruff)"
	@echo "format           Format code with black"
	@echo "type-check       Run type checking with mypy"
	@echo "clean            Clean build artifacts and caches"
	@echo ""

install:
	pip install -e .

install-dev:
	pip install -e ".[dev]"

test:
	pytest tests/ -v

test-coverage:
	pytest tests/ --cov --cov-report=html --cov-report=term-missing

lint:
	ruff check .

format:
	black .

type-check:
	mypy adapters/ materializer/ features/ signals/ simulator/ metrics/ reports/ cli/ contracts/

clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf htmlcov/
	rm -rf .coverage
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.log" -delete

