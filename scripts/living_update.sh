#!/usr/bin/env bash
# The living update, run on the owner's machine so Claude and GPT use the owner's existing
# subscriptions through the `claude` and `codex` CLIs (D026). Works on macOS and Linux.
# Scheduled daily (launchd on macOS: scripts/setup_updater_mac.sh; cron on Linux). Discovery
# runs only when 3 days have passed since the last discovery, so a sleeping laptop just catches
# up; curation runs every day but on at most CURATE_MAX_PER_DAY papers (default 1), to stay
# within the owner's subscription limits while the backlog drains.
# Run by hand any time; FORCE=1 forces discovery:   FORCE=1 scripts/living_update.sh
# (the daily curation budget still applies to manual runs)
#
# Works in its own clone ($UPDATER_DIR), never in a working copy someone is editing. Pushes
# with a repo-scoped deploy key ($DEPLOY_KEY) when one exists, else with normal git auth.
# Each run:
#   1. reset the clone to origin/main and carry over the open queue from the queue branch
#   2. every 3 days: discover new candidates (window = time since the last run, minimum 4 days)
#   3. curate at most 2 a day: Claude drafts, GPT fact-checks, Claude revises, GPT re-checks,
#      Claude gives final approval
#   3b. organize: place published papers into line arcs and tag concepts (same review chain, D034)
#   3b-2. relate: record which earlier atlas papers each paper builds on, with quote-verified evidence (D037)
#   3b-3. results: record a paper's own benchmark numbers for /compare, with quote-verified evidence (D038)
#   4. push approved papers and placements to main (which triggers the site deploy)
#   5. push the remaining queue and the review logs to the queue branch
set -euo pipefail

UPDATER_DIR="${UPDATER_DIR:-$HOME/.local/share/genai-atlas-updater}"
DEPLOY_KEY="${DEPLOY_KEY:-$HOME/.ssh/genai_atlas_deploy}"
QUEUE_BRANCH="living-update/candidates"
LOG_DIR="$HOME/.local/state/genai-atlas-updater"
MIN_HOURS="${MIN_HOURS:-70}"

# launchd and cron start with a bare PATH; claude, codex and python live in user locations.
NVM_BIN="$(ls -d "$HOME"/.nvm/versions/node/*/bin 2>/dev/null | tail -1 || true)"
export PATH="$HOME/.local/bin:${NVM_BIN:+$NVM_BIN:}/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
unset ANTHROPIC_API_KEY OPENAI_API_KEY   # never fall back to paid API billing

if [ -z "${PYTHON:-}" ]; then
  for c in python3.13 python3.12 python3.11 python3; do
    if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
      PYTHON="$(command -v "$c")"; break
    fi
  done
fi
PY="${PYTHON:?no Python 3.10+ found; set PYTHON=/path/to/python3}"

if [ -f "$DEPLOY_KEY" ]; then
  REPO_URL="git@github.com:SaharR1372/genai-atlas.git"
  export GIT_SSH_COMMAND="ssh -i $DEPLOY_KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"
else
  REPO_URL="https://github.com/SaharR1372/genai-atlas.git"
fi

now() { date -u +%Y-%m-%dT%H:%M:%SZ; }
mkdir -p "$LOG_DIR"
exec > >(tee -a "$LOG_DIR/run-$(date +%Y-%m-%d).log") 2>&1
echo "=== living update $(now) ==="

# One run at a time (mkdir is atomic everywhere; flock is not on macOS).
LOCK="$LOG_DIR/lock.d"
if ! mkdir "$LOCK" 2>/dev/null; then
  if [ -n "$(find "$LOCK" -maxdepth 0 -mmin +360 2>/dev/null)" ]; then
    echo "removing a stale lock (older than 6 hours)"; rm -rf "$LOCK"; mkdir "$LOCK"
  else
    echo "another run is in progress; exiting"; exit 0
  fi
fi
on_exit() {
  rc=$?
  rm -rf "$LOCK"
  # A status line a person (or a check) can read without opening the logs; a failure also
  # posts a macOS notification, so a broken updater is never silent again.
  if [ "$rc" -eq 0 ]; then
    echo "ok $(now)" > "$LOG_DIR/last-status"
  else
    echo "FAILED (exit $rc) $(now); see $LOG_DIR/run-$(date +%Y-%m-%d).log" > "$LOG_DIR/last-status"
    command -v osascript >/dev/null && osascript -e \
      "display notification \"Run failed (exit $rc). See $LOG_DIR\" with title \"Atlas living update\"" || true
  fi
}
trap on_exit EXIT

if [ ! -d "$UPDATER_DIR/.git" ]; then
  git clone -q "$REPO_URL" "$UPDATER_DIR"
fi
cd "$UPDATER_DIR"
git config user.name "Atlas living update"
git config user.email "SaharR1372@users.noreply.github.com"

git fetch -q origin
git checkout -q -B main origin/main
git reset -q --hard origin/main
git clean -qfd
git remote set-url origin "$REPO_URL"
git fetch -q origin
if git rev-parse -q --verify "origin/$QUEUE_BRANCH" >/dev/null; then
  # Replace data/monitor wholesale: `git checkout <tree> -- dir` adds and updates files but never
  # deletes them, so a candidate published (and removed) on the queue branch came back from main's
  # copy and was curated again (2026-12-12).
  rm -rf data/monitor
  git checkout "origin/$QUEUE_BRANCH" -- data/monitor/ 2>/dev/null || git checkout -q HEAD -- data/monitor/
fi

# Daily trigger: discovery on a 3-day cadence (MIN_HOURS since the last discovery).
DISCOVER=1
if [ "${FORCE:-0}" != "1" ] && [ -f data/monitor/state.json ]; then
  if ! "$PY" - "$MIN_HOURS" <<'PYEOF'
import json, sys
from datetime import datetime, timezone
last = json.load(open("data/monitor/state.json")).get("last_run")
if last:
    hours = (datetime.now(timezone.utc) - datetime.fromisoformat(last)).total_seconds() / 3600
    if hours < float(sys.argv[1]):
        print(f"last run {hours:.0f}h ago; next run after {sys.argv[1]}h")
        sys.exit(1)
PYEOF
  then DISCOVER=0; fi
fi

"$PY" scripts/validate.py >/dev/null
if [ "$DISCOVER" = "1" ]; then "$PY" -m pipeline.run; else echo "discovery not due; curating only"; fi
# CURATE_ARGS passes options through, e.g. CURATE_ARGS="--requeue welm-image-2026"
"$PY" -m pipeline.curate ${CURATE_ARGS:-} | tee "$LOG_DIR/curate-last.txt"
# 3b. Organize (D034): place published papers into line arcs and tag their concepts, through
#     the same chain (Claude proposes, GPT reviews, Claude approves). At most
#     ORGANIZE_MAX_PER_DAY papers (default 3); today's new paper goes first.
"$PY" -m pipeline.organize ${ORGANIZE_ARGS:-} | tee "$LOG_DIR/organize-last.txt"

# 3b-2. Paper-to-paper relations (D037): Sonnet proposes from the passages naming earlier atlas
#       papers, a quote must appear verbatim in the fetched text, and Haiku confirms it supports the
#       relation. A usage limit stops this step only.
"$PY" -m pipeline.relate | tee "$LOG_DIR/relate-last.txt" || true

# 3b-3. Benchmark results for /compare (D038): Sonnet records a paper's own ImageNet gFID/rFID,
#       GenEval and DPG numbers, each quote must appear verbatim in the fetched text and contain the
#       number, and Haiku confirms the protocol, setting and guidance. A usage limit stops this step only.
"$PY" -m pipeline.results | tee "$LOG_DIR/results-last.txt" || true

# 3c. Weekly correctness check (D034): every line, concept, path and narrative that changed in
#     the last 8 days (by the organizer or by hand) is fact-checked (Claude Haiku) and fixed against
#     the papers' full texts (Claude Sonnet); a fix is kept only if a fresh check then passes.
TEXTCHECK_STAMP="$LOG_DIR/textcheck-last"
if [ ! -f "$TEXTCHECK_STAMP" ] || [ -n "$(find "$TEXTCHECK_STAMP" -mtime +6 2>/dev/null)" ]; then
  "$PY" scripts/audit_text.py check --changed-since 8.days --kind line --kind concept --kind path \
      --kind transition --kind problem | tee "$LOG_DIR/textcheck-last.txt"
  "$PY" scripts/audit_text.py fix --changed-since 8.days --kind line --kind concept --kind path \
      --kind transition --kind problem | tee -a "$LOG_DIR/textcheck-last.txt"
  grep -q "usage limit" "$LOG_DIR/textcheck-last.txt" || touch "$TEXTCHECK_STAMP"
fi
# 3d. Weekly citation refresh (D035): only picks which star the home-page sky map names in each
#     research line. The script itself skips counts younger than six days.
"$PY" scripts/fetch_citations.py | tee "$LOG_DIR/citations-last.txt" || true

"$PY" scripts/validate.py | tail -1

# 4. Published papers and their placements go to main.
if [ -n "$(git status --porcelain -- data/papers data/lines data/concepts data/paths data/relations data/results data/citations.json content docs/audit/text)" ]; then
  n=$(git status --porcelain -- data/papers | grep -c '^??' || true)
  m=$(grep -c '^   applied' "$LOG_DIR/organize-last.txt" || true)
  "$PY" scripts/build_graph.py >/dev/null
  git add data/papers data/lines data/concepts data/paths data/relations data/results data/citations.json content docs/audit/text
  git commit -q -m "Living update: $n new papers, $m placed in the atlas structure (Claude and GPT reviewed)"
  git push -q origin main
  echo "pushed to main: $n new papers, $m placements"
fi

# 5. The queue and review logs go to the queue branch (a working area, never merged).
git checkout -q -B "$QUEUE_BRANCH"
git add -A data/monitor
if ! git diff --cached --quiet; then
  git commit -q -m "Living update queue: $(date +%F)"
fi
git push -q -f origin "$QUEUE_BRANCH"
git checkout -q main
echo "=== done $(now) ==="
