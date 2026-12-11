#!/usr/bin/env bash
# One-time setup of the living update on a Mac (D026). Run from the repo:
#     scripts/setup_updater_mac.sh            # check everything, install the daily job
#     scripts/setup_updater_mac.sh --check    # check only, change nothing
#
# Installs a launchd agent that runs scripts/living_update.sh daily at 09:00. The script
# itself only does work when 3 days have passed since the last run. launchd runs a
# missed job when the Mac wakes, so a closed laptop just runs late.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.genai-atlas.living-update"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
KEY="$HOME/.ssh/genai_atlas_deploy"
LOG_DIR="$HOME/.local/state/genai-atlas-updater"
CHECK_ONLY="${1:-}"
problems=0

NVM_BIN="$(ls -d "$HOME"/.nvm/versions/node/*/bin 2>/dev/null | tail -1 || true)"
export PATH="$HOME/.local/bin:${NVM_BIN:+$NVM_BIN:}/opt/homebrew/bin:/usr/local/bin:$PATH"

ok()   { printf "  ok    %s\n" "$1"; }
bad()  { printf "  TODO  %s\n" "$1"; problems=$((problems + 1)); }

echo "Tools:"
for t in git node claude codex; do
  if command -v "$t" >/dev/null; then ok "$t ($(command -v "$t"))"; else bad "install $t"; fi
done
PY=""
for c in python3.13 python3.12 python3.11 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    PY="$(command -v "$c")"; break
  fi
done
if [ -n "$PY" ]; then
  ok "python ($PY)"
  if "$PY" -c "import yaml, jsonschema, requests, pypdf" 2>/dev/null; then
    ok "python packages"
  else
    bad "$PY -m pip install pyyaml 'jsonschema<5' requests pypdf pytest"
  fi
else
  bad "install Python 3.10+ (brew install python@3.12)"
fi

echo "Logins (subscriptions, not API keys):"
if command -v claude >/dev/null && claude auth status 2>/dev/null | grep -q '"loggedIn": true'; then
  ok "claude signed in"
else
  bad "run: claude   (sign in with your claude.ai account)"
fi
if command -v codex >/dev/null && codex login status 2>&1 | grep -qi "logged in"; then
  ok "codex signed in"
else
  bad "run: codex login   (sign in with your ChatGPT account)"
fi

echo "GitHub push access for the unattended job:"
if [ ! -f "$KEY" ]; then
  if [ "$CHECK_ONLY" = "--check" ]; then
    bad "no deploy key yet (run without --check to create one)"
  else
    mkdir -p "$HOME/.ssh"
    ssh-keygen -q -t ed25519 -N "" -C "genai-atlas living update ($(scutil --get ComputerName 2>/dev/null || hostname))" -f "$KEY"
  fi
fi
if [ -f "$KEY" ]; then
  if GIT_SSH_COMMAND="ssh -i $KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new" \
     git ls-remote git@github.com:SaharR1372/genai-atlas.git HEAD >/dev/null 2>&1; then
    ok "deploy key works (write access is checked on the first push)"
  else
    bad "add this key at GitHub → repo Settings → Deploy keys → Add deploy key, tick 'Allow write access':"
    echo "        $(cat "$KEY.pub")"
  fi
fi

if [ "$CHECK_ONLY" = "--check" ]; then
  echo; echo "$problems item(s) to fix."; exit 0
fi

mkdir -p "$HOME/Library/LaunchAgents" "$LOG_DIR"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$REPO/scripts/living_update.sh</string></array>
  <key>EnvironmentVariables</key>
  <dict><key>PYTHON</key><string>${PY:-python3}</string></dict>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>9</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>$LOG_DIR/launchd.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/launchd.log</string>
</dict>
</plist>
EOF
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo; echo "Installed $LABEL (daily 09:00; does work every 3 days). Logs: $LOG_DIR"
echo "Run one now:   FORCE=1 $REPO/scripts/living_update.sh"
echo "Uninstall:     launchctl bootout gui/\$(id -u)/$LABEL && rm $PLIST"
[ "$problems" -eq 0 ] || echo "Fix the $problems TODO item(s) above first, or the runs will fail."
