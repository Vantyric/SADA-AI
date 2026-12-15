PY := .venv/bin/python
export ORT_DISABLE_TELEMETRY := 1
export HF_HUB_DISABLE_TELEMETRY := 1
export PLAYWRIGHT_BROWSERS_PATH ?= $(CURDIR)/private/browsers
.PHONY: setup install doctor dev demo test e2e benchmark compare report

install:
	uv sync --locked
	$(PY) -m scripts.sample

setup: install
	$(PY) scripts/fetch.py small

doctor:
	@uv --version
	@$(PY) -c 'import platform,sys; from services.api import engine; print(platform.system(),platform.machine(),sys.version); print(engine.name,engine.precision,"verified:",engine.ready); sys.exit(int(not engine.ready))'

dev demo:
	HF_HUB_OFFLINE=1 $(PY) -m uvicorn services.api:app --host 127.0.0.1 --port 8765 --no-proxy-headers --no-access-log

test:
	.venv/bin/ruff check .
	$(PY) -m pytest -q

e2e:
	$(PY) -m playwright install chromium --only-shell
	$(PY) -m scripts.browser_test

benchmark: doctor
	$(PY) -m benchmarks.dialect > reports/dialect.json
	$(PY) -m benchmarks.speech small
	$(PY) -m benchmarks.speech hinted
	$(PY) -m experiments.vocalized

compare:
	uv sync --locked --group comparison
	$(PY) scripts/fetch.py base small cpp
	$(MAKE) benchmark
	$(PY) -m benchmarks.speech base
	$(PY) -m benchmarks.speech cpp
	$(MAKE) report

report:
	$(PY) -m experiments.review > reports/review.json
	$(PY) -m scripts.report
