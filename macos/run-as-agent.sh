#!/bin/bash
# Run the agent as the low-privilege "localagent" user.
# Usage: bash macos/run-as-agent.sh --message "..."   (any local_agent args)
# Requires: bash macos/create-agent-user.sh has been run once.
set -euo pipefail
PROJECT="$(cd "$(dirname "$0")/.." && pwd)"
[ -x "$PROJECT/.venv/bin/python" ] || { echo "ERROR: run bash setup.sh first"; exit 1; }
id localagent >/dev/null 2>&1 || { echo "ERROR: user localagent does not exist — run bash macos/create-agent-user.sh first"; exit 1; }
cd "$PROJECT"
exec sudo -u localagent "$PROJECT/.venv/bin/python" -m local_agent "$@"
