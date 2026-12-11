#!/usr/bin/env bash
# The living update, run on the owner's machine so Claude and GPT use the owner's existing
# subscriptions through the `claude` and `codex` CLIs (D026). Scheduled by cron every 3 days;
# safe to run by hand any time:   scripts/living_update.sh
#
# Works in its own clone ($UPDATER_DIR), never in a working copy someone is editing. Pushes
# with a repo-scoped deploy key ($DEPLOY_KEY). Each run:
#   1. reset the clone to origin/main and carry over the open queue from the queue branch
#   2. discover new candidates (window = time since the last run, minimum 4 days)
#   3. curate the top few: Claude drafts, GPT fact-checks, Claude revises, GPT re-checks
#   4. push approved papers to main (which triggers the site deploy)
#   5. push the remaining queue and the review logs to the queue branch
set -euo pipefail

REPO_SSH="git@github.com:SaharR1372/genai-atlas.git"
UPDATER_DIR="${UPDATER_DIR:-$HOME/.local/share/genai-atlas-updater}"
DEPLOY_KEY="${DEPLOY_KEY:-$HOME/.ssh/genai_atlas_deploy}"
QUEUE_BRANCH="living-update/candidates"
PY="${PYTHON:-/home/exx/anaconda3/bin/python3.11}"
LOG_DIR="$HOME/.local/state/genai-atlas-updater"

# cron starts with a bare PATH; claude and codex live in user-level locations.
export PATH="$HOME/.local/bin:$(ls -d "$HOME"/.nvm/versions/node/*/bin 2>/dev/null | sort -V | tail -1):/usr/local/bin:/usr/bin:/bin"
export GIT_SSH_COMMAND="ssh -i $DEPLOY_KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"
unset ANTHROPIC_API_KEY OPENAI_API_KEY   # never fall back to paid API billing

mkdir -p "$LOG_DIR"
exec > >(tee -a "$LOG_DIR/run-$(date +%F).log") 2>&1
echo "=== living update $(date -Is) ==="

# One run at a time.
exec 9>"$LOG_DIR/lock"
flock -n 9 || { echo "another run is in progress; exiting"; exit 0; }

if [ ! -d "$UPDATER_DIR/.git" ]; then
  git clone -q "$REPO_SSH" "$UPDATER_DIR"
fi
cd "$UPDATER_DIR"
git config user.name "Atlas living update"
git config user.email "SaharR1372@users.noreply.github.com"

git fetch -q origin
git checkout -q -B main origin/main
git reset -q --hard origin/main
git clean -qfd
if git rev-parse -q --verify "origin/$QUEUE_BRANCH" >/dev/null; then
  git checkout "origin/$QUEUE_BRANCH" -- data/monitor/ 2>/dev/null || true
fi

"$PY" scripts/validate.py >/dev/null
"$PY" -m pipeline.run
"$PY" -m pipeline.curate | tee "$LOG_DIR/curate-last.txt"
"$PY" scripts/validate.py | tail -1

# 4. Published papers go to main.
if [ -n "$(git status --porcelain -- data/papers)" ]; then
  n=$(git status --porcelain -- data/papers | grep -c '^??' || true)
  "$PY" scripts/build_graph.py >/dev/null
  git add data/papers site/src/data/graph.json
  git commit -q -m "Living update: $n papers curated by Claude, checked by GPT"
  git push -q origin main
  echo "pushed $n new papers to main"
fi

# 5. The queue and review logs go to the queue branch (a working area, never merged).
git checkout -q -B "$QUEUE_BRANCH"
git add -A data/monitor
if ! git diff --cached --quiet; then
  git commit -q -m "Living update queue: $(date +%F)"
fi
git push -q -f origin "$QUEUE_BRANCH"
git checkout -q main
echo "=== done $(date -Is) ==="
