
# Ascend — Phase 0 verification.
# Rust toolchain pinned by rust-toolchain.toml.

ifeq ($(OS),Windows_NT)
    PY := .venv/Scripts/python.exe
    PIP := .venv/Scripts/python.exe -m pip
    RM := powershell -NoProfile -Command "Remove-Item -Recurse -Force"
    NULL_DEVICE := NUL
else
    export PATH := $(HOME)/.cargo/bin:$(PATH)
    PY := .venv/bin/python
    PIP := .venv/bin/pip
    RM := rm -rf
endif

.PHONY: venv corpus build test-python test-rust verify-phase0 clean

venv:
	python -m venv .venv
	$(PIP) install -q -r requirements-dev.txt

corpus:
	$(PY) tools/build_corpus.py

build:
	cargo build -p ascend-contracts

test-python:
	$(PY) -m pytest

test-rust:
	cargo test --workspace

verify-phase0: build
	@echo "== golden workflow: pydantic engine =="
	$(PY) tools/validate_actions.py examples/actions/golden.jsonl --engine pydantic

	@echo "== golden workflow: jsonschema engine =="
	$(PY) tools/validate_actions.py examples/actions/golden.jsonl --engine jsonschema

	@echo "== attack corpus: pydantic engine (all must be rejected) =="
	$(PY) tools/validate_actions.py examples/actions/attack.jsonl --engine pydantic

	@echo "== attack corpus: jsonschema engine (all must be rejected) =="
	$(PY) tools/validate_actions.py examples/actions/attack.jsonl --engine jsonschema

	@echo "== python test suite =="
	$(PY) -m pytest

	@echo "== rust test suite (unit + corpus parity) =="
	cargo test --workspace

	@echo "== rust CLI: shared corpus vs expected verdicts =="
	target/debug/ascend-validate tests/parity/corpus.jsonl --expected tests/parity/expected.json

	@echo "== python CLI (pydantic): shared corpus vs expected verdicts =="
	$(PY) tools/validate_actions.py tests/parity/corpus.jsonl --engine pydantic --expected tests/parity/expected.json

	@echo "== python CLI (jsonschema): shared corpus vs expected verdicts =="
	$(PY) tools/validate_actions.py tests/parity/corpus.jsonl --engine jsonschema --expected tests/parity/expected.json

	@echo "== cross-language canonical-form diff =="
	$(PY) tools/canonical_diff.py

	@echo "PHASE 0 VERIFIED"

clean:
	cargo clean
ifeq ($(OS),Windows_NT)
	powershell -NoProfile -Command "Remove-Item -Recurse -Force .pytest_cache, tests/python/__pycache__, brain/ascend_brain/__pycache__ -ErrorAction SilentlyContinue"
else
	rm -rf .pytest_cache tests/python/__pycache__ brain/ascend_brain/__pycache__
endif
