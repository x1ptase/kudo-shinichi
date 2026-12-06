VENV   := .venv
PY     := $(VENV)/bin/python
PIP    := $(VENV)/bin/pip
STAMP  := $(VENV)/.installed

.DEFAULT_GOAL := help
.PHONY: help setup run test lint clean distclean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-10s %s\n", $$1, $$2}'
	@echo ""
	@echo "  Example: make run NAME=user123 ARGS=\"--site GitHub --print-all\""

$(STAMP): requirements.txt pyproject.toml
	python3 -m venv $(VENV)
	$(PIP) install -q --upgrade pip
	$(PIP) install -q -r requirements.txt
	$(PIP) install -q -e . pytest jsonschema rstr ruff
	@touch $(STAMP)

setup: $(STAMP) ## Create .venv and install dependencies

run: $(STAMP) ## Scan a username: make run NAME=name [ARGS="..."]
	@test -n "$(NAME)" || (echo "Usage: make run NAME=<username> [ARGS=\"--site GitHub\"]"; exit 1)
	$(PY) -m shinichi_project $(ARGS) $(NAME)

test: $(STAMP) ## Run offline tests
	PATH="$(CURDIR)/$(VENV)/bin:$$PATH" $(PY) -m pytest -q -m "not online"

lint: $(STAMP) ## Run ruff
	$(VENV)/bin/ruff check

clean: ## Remove caches and build leftovers
	find . -name __pycache__ -not -path "./$(VENV)/*" -not -path "./.git/*" -prune -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache *.egg-info

distclean: clean ## Also remove .venv
	rm -rf $(VENV)
