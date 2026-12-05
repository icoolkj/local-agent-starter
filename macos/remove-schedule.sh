#!/bin/bash
# Remove a launchd schedule installed by install-schedule.sh (macOS).
# Usage: bash macos/remove-schedule.sh <name>
set -euo pipefail
NAME="${1:-}"; [ -n "$NAME" ] || { echo "Usage: bash macos/remove-schedule.sh <name>"; exit 1; }
LABEL="com.muse.local-agent.$NAME"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || launchctl unload "$HOME/Library/LaunchAgents/$LABEL.plist" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
echo "Removed $LABEL"
