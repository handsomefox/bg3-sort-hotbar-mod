UV ?= uv
TOOLS := .tools/bin

.DEFAULT_GOAL := help

help:
	@echo "make tools      install pinned StyLua, selene and LSLib into .tools/"
	@echo "make check      format check, lint and tests (Lua and Python)"
	@echo "make test       tests only"
	@echo "make fmt        format Lua and Python"
	@echo "make pak        build dist/HotbarSorter.pak and dist/HotbarSorter-v<version>.zip"
	@echo "make fixtures   regenerate tests/fixtures from ref/ (see AGENTS.md)"
	@echo "make version    print the mod version from meta.lsx"
	@echo "make clean      remove dist/"

tools:
	scripts/install-tools.sh

check: tools
	$(TOOLS)/stylua --check mod
	$(TOOLS)/selene mod
	$(UV) run --frozen ruff format --check
	$(UV) run --frozen ruff check
	$(UV) run --frozen pytest -q

test:
	$(UV) run --frozen pytest -q

fmt: tools
	$(TOOLS)/stylua mod
	$(UV) run --frozen ruff format

pak: tools
	$(UV) run --frozen python tools/pack.py

fixtures: tools
	$(UV) run --frozen python tools/fixtures.py

version:
	@$(UV) run --frozen python tools/pack.py --version

clean:
	rm -rf dist

.PHONY: help tools check test fmt pak fixtures version clean
