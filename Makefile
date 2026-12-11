PYTHONPATH := services/api
UV_CACHE_DIR := .cache/uv
export UV_CACHE_DIR

.PHONY: setup dev doctor generate validate test demo report clean
setup:
	python3 scripts/setup-env.py
	uv sync --locked
	pnpm install --dir apps/web --frozen-lockfile
	python3 scripts/install-tools.py

dev:
	python3 scripts/dev.py

doctor:
	PYTHONPATH=$(PYTHONPATH) uv run --locked --project . fhir-workbench doctor

generate:
	PYTHONPATH=$(PYTHONPATH) uv run --locked --project . fhir-workbench generate --population 100 --seed 42042 --module diabetes

validate:
	PYTHONPATH=$(PYTHONPATH) uv run --locked --project . fhir-workbench validate --population "$${POPULATION_ID:-latest}"

# Core checks and UI build are exercised separately; docker-backed integration checks are opt-in.
test:
	uv run --locked --project . python -m pytest -q
	pnpm --dir apps/web exec tsc --noEmit

demo:
	docker compose up -d
	PYTHONPATH=$(PYTHONPATH) uv run --locked --project . fhir-workbench generate --population 100 --seed 42042 --module diabetes

report:
	@printf 'Report generation is not available yet.\n'

clean:
	@rm -rf apps/web/.next artifacts/populations artifacts/runs
