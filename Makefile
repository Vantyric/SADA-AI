PY := .venv/bin/python
export ORT_DISABLE_TELEMETRY := 1
export HF_HUB_DISABLE_TELEMETRY := 1
export PLAYWRIGHT_BROWSERS_PATH ?= $(CURDIR)/private/browsers
.PHONY: setup install doctor dev demo test e2e benchmark compare report release sound-setup offline

install:
	uv sync --locked
	$(PY) -m scripts.sample

setup: install
	$(PY) scripts/fetch.py small

sound-setup:
	$(PY) scripts/fetch.py yamnet

doctor:
	$(PY) -m scripts.doctor

dev demo:
	HF_HUB_OFFLINE=1 $(PY) -m uvicorn services.api:app --host 127.0.0.1 --port 8765 --no-proxy-headers --no-access-log

test:
	.venv/bin/ruff check .
	$(PY) -m pytest -q

e2e:
	$(PY) -m playwright install chromium --only-shell
	$(PY) -m scripts.browser_test

offline:
	/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network-outbound)' $(PY) -m scripts.offline

benchmark: doctor
	mkdir -p private/benchmark
	$(PY) -m benchmarks.language > private/benchmark/language.json
	$(PY) -m benchmarks.frozen private/benchmark/frozen.json
	$(PY) -m benchmarks.iq legacy private/benchmark/asr-legacy.json
	@if [ "$$(uname -s):$$(uname -m)" = Darwin:arm64 ]; then $(PY) -m benchmarks.iq balanced private/benchmark/asr-balanced.json; fi

compare: benchmark
	$(PY) scripts/fetch.py turbo
	$(PY) -m benchmarks.iq turbo private/benchmark/asr-turbo.json

report:
	$(PY) -m scripts.report

release:
	$(PY) -m scripts.release

.PHONY: hybrid-e2e secret-scan model-status hybrid-price-plan
hybrid-e2e:
	$(PY) -m scripts.browser_hybrid

secret-scan:
	git check-ignore -q .env
	$(PY) -m scripts.check_secrets

model-status:
	$(PY) -m scripts.model_access

hybrid-price-plan:
	$(PY) -m benchmarks.hybrid --example

.PHONY: validation-plan validation-local
validation-plan:
	$(PY) -m scripts.validation_plan

validation-local:
	/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network-outbound)' $(PY) -m scripts.validation_plan --local

.PHONY: validation-e2e
validation-e2e:
	$(PY) -m scripts.browser_validation

.PHONY: zero-e2e mlx-setup mlx-models
zero-e2e:
	$(PY) -m scripts.browser_zero

mlx-setup:
	uv sync --locked --group mlx

mlx-models:
	$(PY) -m scripts.fetch mlx-turbo-q4
	$(PY) -m scripts.fetch mlx-qwen15-q4

.PHONY: text-lora sign-synthetic
text-lora:
	/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network-outbound)' $(PY) -m benchmarks.local_text --prepare private/v5-text-data
	/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network-outbound)' .venv/bin/mlx_lm.lora --model "$(CURDIR)/models/mlx-qwen15-q4" --train --data "$(CURDIR)/private/v5-text-data" --adapter-path "$(CURDIR)/private/v5-adapter" --mask-prompt --num-layers 4 --iters 24 --batch-size 1 --max-seq-length 160 --learning-rate 2e-5 --seed 17 --steps-per-report 6 --steps-per-eval 12 --val-batches 8 --save-every 24

sign-synthetic:
	/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network-outbound)' $(PY) -m signlab.tcn

.PHONY: visual-e2e
visual-e2e:
	$(PY) -m scripts.browser_visual
