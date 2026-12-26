#!/usr/bin/env bash
# Create the isolated project environment (.venv) and install pinned dependencies.
# Does not touch any other Python environment, Conda install or GPU driver.
#
# Usage (Git Bash, from anywhere):  bash scripts/setup_env.sh
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "$PROJECT_ROOT"

CINEMA_COMMIT="c10daa1d93f0ea28d8b9ad9206b0f673d25805c1"
TORCH_INDEX="https://download.pytorch.org/whl/cu128"

# 1. Upstream repository pinned to the recorded commit.
if [ ! -d third_party/CineMA/.git ]; then
  git clone https://github.com/mathpluscode/CineMA third_party/CineMA
fi
git -C third_party/CineMA checkout -q "$CINEMA_COMMIT"

# 2. Isolated virtual environment (Python 3.11, as targeted by upstream).
if [ ! -x "$PY" ]; then
  uv venv --python 3.11 .venv
  source "$PROJECT_ROOT/scripts/env.sh"   # re-resolve PY for this platform
fi

# 3. GPU PyTorch: versions from upstream uv.lock, CUDA 12.8 wheels (bundled CUDA runtime).
uv pip install --python "$PY" --index-url "$TORCH_INDEX" \
  "torch==2.11.0+cu128" "torchvision==0.26.0+cu128"

# 4. CineMA (editable, pinned deps from its pyproject.toml) plus extras used by the
#    example scripts and by this project. constraints.txt keeps the CUDA torch build.
uv pip install --python "$PY" -c configs/constraints.txt \
  -e third_party/CineMA -r configs/requirements-extra.txt

# Record versions; replace this machine's absolute project path so the file can be shared.
ROOT_URL="$(cd "$PROJECT_ROOT" && (pwd -W 2>/dev/null || pwd))"
uv pip freeze --python "$PY" | sed "s#file:///${ROOT_URL#/}#file:///<project root>#" > docs/environment-freeze.txt
echo "Environment ready: $PY"
