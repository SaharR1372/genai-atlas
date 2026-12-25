#!/usr/bin/env bash
# One-time setup of the living update on a Mac. Run from the repo:
#     scripts/setup_updater_mac.sh            # check everything, install the daily job
#     scripts/setup_updater_mac.sh --check    # check only, change nothing
#
# Installs a launchd agent that runs scripts/living_update.sh daily at 09:00. Each run curates
# at most one paper; discovery runs only when about 3 days have passed since the last. launchd runs a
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

# launchd jobs may not read ~/Documents (macOS privacy protection: "Operation not permitted"),
# and the repo usually lives there. So the job runs a launcher in ~/.local/bin that fetches
# the current living_update.sh from GitHub into the updater's own clone and runs that copy.
LAUNCHER="$HOME/.local/bin/genai-atlas-update"
mkdir -p "$HOME/.local/bin" "$HOME/Library/LaunchAgents" "$LOG_DIR"
cat > "$LAUNCHER" <<'LEOF'
#!/bin/bash
# Launcher for the genai-atlas living update (written by scripts/setup_updater_mac.sh).
# Lives outside ~/Documents, which macOS does not let launchd jobs read.
set -euo pipefail
UPDATER_DIR="${UPDATER_DIR:-$HOME/.local/share/genai-atlas-updater}"
KEY="${DEPLOY_KEY:-$HOME/.ssh/genai_atlas_deploy}"
if [ -x "$UPDATER_DIR/scripts/github_ssh.sh" ]; then   # port 22, or 443 when 22 does not answer
  export DEPLOY_KEY="$KEY" GIT_SSH_VARIANT=ssh GIT_SSH_COMMAND="'$UPDATER_DIR/scripts/github_ssh.sh'"
else
  export GIT_SSH_COMMAND="ssh -i $KEY -o IdentitiesOnly=yes -o ConnectTimeout=20 -o StrictHostKeyChecking=accept-new"
fi
START_TRIES="${START_TRIES:-45}"
START_WAIT="${START_WAIT:-60}"   # seconds between tries
LOG_DIR="${LOG_DIR:-$HOME/.local/state/genai-atlas-updater}"
mkdir -p "$LOG_DIR"
# The 09:00 start often lands right after the laptop wakes, before the network is up: retry
# for about an hour, and if GitHub is still unreachable, record the failure where the
# health check and the notification look, instead of exiting silently.
fail() {
  echo "FAILED (launcher: $1) $(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$LOG_DIR/last-status"
  command -v osascript >/dev/null && osascript -e \
    "display notification \"Could not start: $1\" with title \"Atlas living update\"" || true
  exit 1
}
fetched=0
for i in $(seq 1 "$START_TRIES"); do
  if { [ -d "$UPDATER_DIR/.git" ] || git clone -q git@github.com:SaharR1372/genai-atlas.git "$UPDATER_DIR"; } \
     && git -C "$UPDATER_DIR" fetch -q origin main; then fetched=1; break; fi
  echo "launcher: GitHub not reachable (attempt $i of $START_TRIES); retrying in ${START_WAIT}s"
  sleep "$START_WAIT"
done
[ "$fetched" = 1 ] || fail "GitHub unreachable after $START_TRIES attempts"
script="$(mktemp -t genai-atlas-update)"
git -C "$UPDATER_DIR" show origin/main:scripts/living_update.sh > "$script"
exec /bin/bash "$script" "$@"
LEOF
chmod +x "$LAUNCHER"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>$LAUNCHER</string></array>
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
echo; echo "Installed $LABEL (daily 09:00; discovery about every 3 days, at most one new paper a day). Logs: $LOG_DIR"
echo "Run one now:   FORCE=1 $REPO/scripts/living_update.sh"
echo "Uninstall:     launchctl bootout gui/\$(id -u)/$LABEL && rm $PLIST"
[ "$problems" -eq 0 ] || echo "Fix the $problems TODO item(s) above first, or the runs will fail."
