.PHONY: all ci fmt lint test test-py quality bootstrap doctor help cli clean-workspaces clean-local-caches

all: ci

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "\033[36m%-15s\033[0m %s\n", $$1, $$2}'

# Gate runs once: quality_gate.sh already enforces the LOC and markdown gate,
# so `ci` does not invoke `fmt`/`lint`/`quality` together (that ran it 3x).
# Python and BATS both run, so a green `ci` covers the suites CI runs.
ci: fmt test-py test

fmt: ## Run full quality gate
	@./scripts/quality_gate.sh

lint: ## Run LOC gate
	@./scripts/loc_gate.sh

# The BATS suite asserts default gate behaviour. Clear the CI-only overrides
# that `make ci` exports, so the suite tests the defaults, not the overrides.
test: ## Run BATS tests
	@if ! command -v bats >/dev/null 2>&1; then \
		echo "test: SKIPPED (bats is not installed - install it to run tests/*.bats)"; \
	elif [ -z "$$(ls tests/*.bats 2>/dev/null)" ]; then \
		echo "test: SKIPPED (no tests/*.bats files in this repository)"; \
	else \
		SKIP_GLOBAL_HOOKS_CHECK= QUALITY_GATE_STRICT_SKIPS= bats tests/*.bats; \
	fi

test-py: ## Run Python tests
	@if ! command -v python3 >/dev/null 2>&1; then \
		echo "test-py: FAILED (python3 is not installed)"; \
		exit 1; \
	fi
	@if ! python3 -c 'import pytest' >/dev/null 2>&1; then \
		echo "test-py: FAILED (pytest is not installed - install requirements-dev.lock)"; \
		exit 1; \
	fi
	@python3 -m pytest -q

quality: ## Run quality gate (skip hook check)
	@SKIP_GLOBAL_HOOKS_CHECK=true ./scripts/quality_gate.sh

bootstrap: ## Bootstrap the repo (skills, hooks, validation)
	@./scripts/bootstrap.sh

doctor: ## Run environment diagnostics
	@./scripts/doctor.sh

cli: ## Show CLI help
	@./bin/agent-toolkit help


clean-workspaces: ## Remove local skill eval workspaces and heavy local caches
	@find .agents/skills -maxdepth 1 -type d -name '*-workspace' -exec rm -rf {} + 2>/dev/null || true
	@rm -rf .agents/skills/*/node_modules 2>/dev/null || true
	@echo "Removed local skill workspaces (gitignored)."

clean-local-caches: clean-workspaces ## Also clear common local agent caches
	@rm -rf .mimocode/node_modules .opencode/node_modules 2>/dev/null || true
	@find . -type d -name '__pycache__' ! -path './.git/*' -exec rm -rf {} + 2>/dev/null || true
	@echo "Cleared local node_modules/__pycache__ under tooling dirs where safe."
