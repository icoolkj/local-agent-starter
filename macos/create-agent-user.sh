#!/bin/bash
# Create a dedicated low-privilege macOS user "localagent" and hand the
# project directory to it, so the agent runs with fewer rights than you.
# Run: bash macos/create-agent-user.sh   (it re-runs itself with sudo)
# Undo: bash macos/restore-ownership.sh
# Your account keeps full access through group 'staff' (770/660).
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then exec sudo "$0" "$@"; fi
PROJECT="$(cd "$(dirname "$0")/.." && pwd)"
USER_NAME="localagent"
if dscl . -read "/Users/$USER_NAME" >/dev/null 2>&1; then
  echo "User $USER_NAME already exists; only fixing project permissions."
else
  NEXT_UID=$(dscl . -list /Users UniqueID | awk '$2 >= 501 {print $2}' | sort -n | tail -1)
  NEXT_UID=$((NEXT_UID + 1))
  dscl . -create "/Users/$USER_NAME"
  dscl . -create "/Users/$USER_NAME" UserShell /bin/bash
  dscl . -create "/Users/$USER_NAME" RealName "Local Agent"
  dscl . -create "/Users/$USER_NAME" UniqueID "$NEXT_UID"
  dscl . -create "/Users/$USER_NAME" PrimaryGroupID 20
  dscl . -create "/Users/$USER_NAME" NFSHomeDirectory "/Users/$USER_NAME"
  dscl . -create "/Users/$USER_NAME" Password "*"
  mkdir -p "/Users/$USER_NAME"
  chown "$USER_NAME:staff" "/Users/$USER_NAME"
  chmod 700 "/Users/$USER_NAME"
  echo "Created user $USER_NAME (UID $NEXT_UID, no password login)."
fi
echo "About to chown $PROJECT to $USER_NAME:staff and set 770/660 permissions."
echo "Your account keeps full access through group 'staff'."
read -r -p "Continue? [y/N] " ans
case "$ans" in y|Y) ;; *) echo "Aborted; nothing changed."; exit 0;; esac
chown -R "$USER_NAME:staff" "$PROJECT"
find "$PROJECT" -type d -exec chmod 770 {} +
find "$PROJECT" -type f -exec chmod 660 {} +
find "$PROJECT/.venv/bin" -type f -exec chmod 770 {} + 2>/dev/null || true
find "$PROJECT" -name "*.sh" -type f -exec chmod 770 {} +
echo "Done. Run the agent as this user with: bash macos/run-as-agent.sh --message \"...\""
echo "To undo: bash macos/restore-ownership.sh"
