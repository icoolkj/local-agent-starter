#!/bin/bash
# One-time setup for the local agent starter (macOS / Linux).
# Creates a venv, installs the package, prepares .env, and unpacks the
# Manus skill bundle into skills/ if the zip is present.
set -euo pipefail
cd "$(dirname "$0")"

python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" \
  || { echo "ERROR: Python 3.10+ is required (python3 --version)"; exit 1; }

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -e .

mkdir -p workspace data logs

if [ ! -f .env ]; then
  cp .env.example .env
  echo "created .env from .env.example — edit it (API_BASE_URL / API_KEY / MODEL) before running"
fi

if [ -f local-agent-skills-bundle.zip ] && [ ! -d "skills/.local-agent-skills-bundle" ]; then
  unzip -q local-agent-skills-bundle.zip -d skills
  echo "unpacked the Manus skill bundle into skills/.local-agent-skills-bundle/ (reference material only — see docs/HOW-IT-WORKS.md)"
fi

echo ""
echo "Setup done. Next:"
echo "  1. Edit .env (pick the vLLM option or a commercial API)"
echo "  2. source .venv/bin/activate"
echo "  3. python -m local_agent --message \"列出工作区中的文件\""
echo "  4. Run the checks: python3 tests/test_loop.py"
