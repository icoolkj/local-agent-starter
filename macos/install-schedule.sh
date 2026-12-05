#!/bin/bash
# Install a launchd schedule that runs the local agent on a timer (macOS).
# Usage: bash macos/install-schedule.sh <name> <interval-seconds> "<message>"
# Example: bash macos/install-schedule.sh morning 3600 "检查工作区并把新文件列出来"
# Remove: bash macos/remove-schedule.sh <name>
set -euo pipefail
NAME="${1:-}"; INTERVAL="${2:-}"; MESSAGE="${3:-}"
[ -n "$NAME" ] && [ -n "$INTERVAL" ] && [ -n "$MESSAGE" ] || { echo "Usage: bash macos/install-schedule.sh <name> <interval-seconds> \"<message>\""; exit 1; }
case "$NAME" in *[!A-Za-z0-9_-]*) echo "ERROR: name must be [A-Za-z0-9_-]"; exit 1;; esac
case "$INTERVAL" in ''|*[!0-9]*) echo "ERROR: interval must be seconds (integer)"; exit 1;; esac
[ "$INTERVAL" -ge 60 ] || { echo "ERROR: interval must be >= 60 seconds"; exit 1; }
PROJECT="$(cd "$(dirname "$0")/.." && pwd)"
[ -x "$PROJECT/.venv/bin/python" ] || { echo "ERROR: run bash setup.sh first"; exit 1; }
[ -f "$PROJECT/.env" ] || { echo "ERROR: .env missing — copy .env.example and fill it in"; exit 1; }
PLIST="$HOME/Library/LaunchAgents/com.muse.local-agent.$NAME.plist"
mkdir -p "$HOME/Library/LaunchAgents"
python3 - "$PROJECT/macos/com.muse.local-agent.plist" "$PLIST" "$NAME" "$PROJECT" "$INTERVAL" "$MESSAGE" <<'EOF'
import sys
from xml.sax.saxutils import escape
template, out, name, project, interval, message = sys.argv[1:7]
text = open(template, encoding='utf-8').read()
for key, val in [('__NAME__', escape(name)), ('__PROJECT__', escape(project)),
                 ('__INTERVAL__', interval), ('__MESSAGE__', escape(message))]:
    text = text.replace(key, val)
open(out, 'w', encoding='utf-8').write(text)
EOF
launchctl bootout "gui/$(id -u)/com.muse.local-agent.$NAME" 2>/dev/null || true
if launchctl bootstrap "gui/$(id -u)" "$PLIST" 2>/dev/null; then
  echo "Scheduled '$NAME' every ${INTERVAL}s: $PLIST"
else
  launchctl load "$PLIST"
  echo "Scheduled '$NAME' every ${INTERVAL}s (via load): $PLIST"
fi
echo "Check: launchctl list | grep local-agent"
echo "Logs: $PROJECT/logs/schedule-$NAME.out.log and .err.log"
