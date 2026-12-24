VENV   := .venv
PY     := $(VENV)/bin/python
PIP    := $(VENV)/bin/pip
STAMP  := $(VENV)/.installed

# First interpreter found that is Python 3.10 or newer. Override with PYTHON=...
PYTHON ?= $(shell for p in python3.13 python3.12 python3.11 python3.10 python3; do \
	command -v $$p >/dev/null 2>&1 && $$p -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null \
	&& { echo $$p; break; }; done)

.DEFAULT_GOAL := help
.PHONY: help setup hooks run test lint clean distclean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-10s %s\n", $$1, $$2}'
	@echo ""
	@echo "  Example: make run NAME=user123 ARGS=\"--site GitHub --print-all\""

$(STAMP): pyproject.toml
	@test -n "$(PYTHON)" || (echo "Python 3.10 or newer is required. Install one or pass PYTHON=/path/to/python3"; exit 1)
	@if [ -x $(PY) ] && ! $(PY) -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then \
		echo "$(VENV) uses Python older than 3.10. Run 'make distclean' and try again."; exit 1; fi
	$(PYTHON) -m venv $(VENV)
	$(PIP) install -q --upgrade pip
	$(PIP) install -q -e . pytest jsonschema rstr ruff
	@touch $(STAMP)

setup: $(STAMP) hooks ## Create .venv, install dependencies and git hooks

hooks: ## Use the repo's git hooks (block commits and pushes to main)
	git config core.hooksPath .githooks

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
