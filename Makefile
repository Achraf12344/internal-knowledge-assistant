PYTHON := .venv/bin/python
PIP := .venv/bin/pip
UVICORN := .venv/bin/uvicorn
PYTEST := .venv/bin/pytest
RUFF := .venv/bin/ruff
APP_MODULE := app.main:app
HOST := 127.0.0.1
PORT := 8000

.PHONY: install run dev lint format test health

install:
	$(PIP) install -e .[dev]

run:
	$(UVICORN) $(APP_MODULE) --host $(HOST) --port $(PORT)

dev:
	$(UVICORN) $(APP_MODULE) --host $(HOST) --port $(PORT) --reload

lint:
	$(RUFF) check app tests

format:
	$(RUFF) format app tests

test:
	$(PYTEST)

health:
	curl -s http://$(HOST):$(PORT)/health
