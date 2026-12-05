#!/bin/bash
# Give the project directory back to your own account (undoes
# create-agent-user.sh). The "localagent" user itself is left in place;
# remove it with: sudo dscl . -delete /Users/localagent
# Run: bash macos/restore-ownership.sh   (it re-runs itself with sudo)
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then exec sudo "$0" "$@"; fi
PROJECT="$(cd "$(dirname "$0")/.." && pwd)"
OWNER="${SUDO_USER:-}"
if [ -z "$OWNER" ] || [ "$OWNER" = "root" ]; then
  echo "ERROR: run this as yourself (it re-runs with sudo), not as root."; exit 1
fi
chown -R "$OWNER:staff" "$PROJECT"
find "$PROJECT" -type d -exec chmod 755 {} +
find "$PROJECT" -type f -exec chmod 644 {} +
find "$PROJECT" -name "*.sh" -type f -exec chmod 755 {} +
find "$PROJECT/.venv/bin" -type f -exec chmod 755 {} + 2>/dev/null || true
echo "Ownership restored to $OWNER."
