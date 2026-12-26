#!/usr/bin/env bash
# Source this file (Git Bash) to get the project-local environment variables.
# Everything (venv, package cache, model cache) stays inside the project folder.
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PROJECT_ROOT
export UV_CACHE_DIR="$PROJECT_ROOT/.cache/uv"
export HF_HOME="$PROJECT_ROOT/models/hf_cache"
export HF_HUB_DISABLE_TELEMETRY=1
export WANDB_MODE=disabled
export MPLBACKEND=Agg
export PYTHONUTF8=1
if [ -f "$PROJECT_ROOT/.venv/bin/python" ]; then export PY="$PROJECT_ROOT/.venv/bin/python"   # Linux / macOS
else export PY="$PROJECT_ROOT/.venv/Scripts/python.exe"; fi                              # Windows (Git Bash)
