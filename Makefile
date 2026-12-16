# Kaveri Hostel Voice Agent — Task Runner
# Works with GNU Make via Git Bash, WSL, or any POSIX shell on Windows.
# On WSL/Linux replace Scripts/ with bin/ in the PYTHON/PIP lines.

.DEFAULT_GOAL := help
.PHONY: help setup pull-model run check clean

# ── Paths (Windows .venv layout) ──────────────────────────────────────────
PYTHON  := .venv/Scripts/python
PIP     := .venv/Scripts/pip
UVICORN := .venv/Scripts/uvicorn
OLLAMA  := $(LOCALAPPDATA)/Programs/Ollama/ollama.exe

# ── Targets ───────────────────────────────────────────────────────────────

## help: Print this usage message
help:
	@echo ""
	@echo "  Kaveri Hostel Voice Agent"
	@echo "  ------------------------------------------------"
	@echo "  make setup       Create .venv and install project"
	@echo "  make pull-model  Pull qwen2.5:7b via Ollama (one-time ~4 GB)"
	@echo "  make run         Start FastAPI server on http://127.0.0.1:8000"
	@echo "  make check       Syntax-check all Python source files"
	@echo "  make clean       Remove .venv, caches, build artefacts, and DB"
	@echo ""

## setup: Create .venv and install the package (editable) with all deps
setup:
	python -m venv .venv
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -e .
	@echo ""
	@echo "  Setup complete. Run 'make pull-model' next (first-time only)."

## pull-model: Download the Ollama LLM (run once; requires Ollama installed)
pull-model:
	cmd /c "$(OLLAMA) pull qwen2.5:1.5b"

## run: Launch the Uvicorn development server with auto-reload
run:
	$(UVICORN) app:app --reload --host 127.0.0.1 --port 8000

## check: Compile-check all Python source files for syntax errors
check:
	$(PYTHON) -m py_compile app.py brain.py speech.py tools.py
	@echo "  All Python files passed syntax check."

## clean: Remove generated artefacts, virtual environment, and database
clean:
	rm -rf .venv __pycache__ *.egg-info build dist hostel_ops.db
	rm -f static/audio/*.wav
	@echo "  Clean complete."
