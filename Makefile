.PHONY: help install install-web test demo build

PY ?= .venv/bin/python
PIP ?= .venv/bin/pip

help:
	@echo "Wolf-Pak Intake Agent"
	@echo "  make demo    install if needed, then run the API and the web app"
	@echo "  make test    run the classification and API tests"
	@echo "  make build   typecheck and build the frontend"
	@echo "  docker compose up --build    run both in containers (http://localhost:8080)"

install:
	python3 -m venv .venv
	$(PIP) install -r backend/requirements.txt

install-web:
	cd frontend && npm install

test:
	$(PY) -m pytest -q

build:
	cd frontend && npm run build

demo:
	@if [ ! -x .venv/bin/uvicorn ]; then $(MAKE) install; fi
	@if [ ! -d frontend/node_modules ]; then $(MAKE) install-web; fi
	bash scripts/demo.sh
