#!/usr/bin/env bash
# The living update, run on the maintainer's machine so Claude and GPT use the maintainer's existing
# subscriptions through the `claude` and `codex` CLIs. Works on macOS and Linux.
# Scheduled daily (launchd on macOS: scripts/setup_updater_mac.sh; cron on Linux). Discovery
# runs only when 3 days have passed since the last discovery, so a sleeping laptop just catches
# up; curation runs every day but on at most CURATE_MAX_PER_DAY papers (default 1), to stay
# within the maintainer's subscription limits while the backlog drains.
# Run by hand any time; FORCE=1 forces discovery:   FORCE=1 scripts/living_update.sh
# (the daily curation budget still applies to manual runs)
# NO_PUSH=1 runs everything, including the pre-push checks, but pushes nothing (a dry run).
#
# Works in its own clone ($UPDATER_DIR), never in a working copy someone is editing. Pushes
# with a repo-scoped deploy key ($DEPLOY_KEY) when one exists, else with normal git auth.
# Each run:
#   1. reset the clone to origin/main and carry over the open queue from the queue branch
#   2. every 3 days: discover new candidates (window = time since the last run, minimum 4 days)
#   3. curate at most CURATE_MAX_PER_DAY a day (default 1): Claude drafts, GPT fact-checks (Claude
#      Opus when GPT is unavailable), Claude revises, the reviewer re-checks, Claude approves
#   3b. organize: place published papers into line arcs and tag concepts (same review chain)
#   3b-2. relate: record which earlier atlas papers each paper builds on, with quote-verified evidence
#   3b-3. results: record a paper's own benchmark numbers for /compare, with quote-verified evidence
#   4. run the tests, build the site and check its links; only then push approved papers and
#      placements to main (which triggers the site deploy). A failed check pushes nothing to main,
#      saves the commit as a patch in $LOG_DIR and marks the run FAILED.
#   5. push the remaining queue and the review logs to the queue branch
set -euo pipefail

UPDATER_DIR="${UPDATER_DIR:-$HOME/.local/share/genai-atlas-updater}"
DEPLOY_KEY="${DEPLOY_KEY:-$HOME/.ssh/genai_atlas_deploy}"
QUEUE_BRANCH="living-update/candidates"
LOG_DIR="${LOG_DIR:-$HOME/.local/state/genai-atlas-updater}"
PUSH_RETRY_WAIT="${PUSH_RETRY_WAIT:-120}"   # seconds between tries when GitHub cannot be reached
PUSH_TRIES="${PUSH_TRIES:-15}"              # with the wait above: up to about 28 minutes per git call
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

if [ -n "${REPO_URL:-}" ]; then
  :   # an explicit REPO_URL (e.g. a local clone for a dry run) wins
elif [ -f "$DEPLOY_KEY" ]; then
  REPO_URL="git@github.com:SaharR1372/genai-atlas.git"
  if [ -x "$UPDATER_DIR/scripts/github_ssh.sh" ]; then   # port 22, or 443 when 22 does not answer
    export DEPLOY_KEY GIT_SSH_VARIANT=ssh GIT_SSH_COMMAND="'$UPDATER_DIR/scripts/github_ssh.sh'"
  else
    export GIT_SSH_COMMAND="ssh -i $DEPLOY_KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"
  fi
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
git checkout -q -f -B main origin/main
git reset -q --hard origin/main
git clean -qfd
git remote set-url origin "$REPO_URL"
git fetch -q origin
# data/monitor (the queue, review logs, discovery state) lives only on the queue branch; main
# ignores it. Replace it wholesale from the branch, into the working tree only, so nothing of it is
# staged on main (a `git checkout <tree> -- dir` would stage it, and it never deletes files, which
# once brought a published candidate back to be curated again, 2026-12-12).
rm -rf data/monitor
if git rev-parse -q --verify "origin/$QUEUE_BRANCH" >/dev/null; then
  git archive "origin/$QUEUE_BRANCH" data/monitor 2>/dev/null | tar -x \
    || echo "queue branch has no data/monitor; starting with an empty queue"
fi
mkdir -p data/monitor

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
# 3b. Organize: place published papers into line arcs and tag their concepts, through
#     the same chain (Claude proposes, GPT reviews, Claude approves). At most
#     ORGANIZE_MAX_PER_DAY papers (default 3); today's new paper goes first.
"$PY" -m pipeline.organize ${ORGANIZE_ARGS:-} | tee "$LOG_DIR/organize-last.txt"

# 3b-2. Paper-to-paper relations: Sonnet proposes from the passages naming earlier atlas
#       papers, a quote must appear verbatim in the fetched text, and Haiku confirms it supports the
#       relation. A usage limit stops this step only.
"$PY" -m pipeline.relate | tee "$LOG_DIR/relate-last.txt" || true

# 3b-3. Benchmark results for /compare: Sonnet records a paper's own ImageNet gFID/rFID,
#       GenEval and DPG numbers, each quote must appear verbatim in the fetched text and contain the
#       number, and Haiku confirms the protocol, setting and guidance. A usage limit stops this step only.
"$PY" -m pipeline.results | tee "$LOG_DIR/results-last.txt" || true

# 3c. Weekly correctness check: every line, concept, path and narrative that changed in
#     the last 8 days (by the organizer or by hand) is fact-checked (Claude Haiku) and fixed against
#     the papers' full texts (Claude Sonnet); a fix is kept only if a fresh check then passes.
TEXTCHECK_STAMP="$LOG_DIR/textcheck-last"
export AUDIT_TEXT_DIR="$LOG_DIR/audit-text"   # check records live next to the logs, not in the repository
mkdir -p "$AUDIT_TEXT_DIR"
if [ ! -f "$TEXTCHECK_STAMP" ] || [ -n "$(find "$TEXTCHECK_STAMP" -mtime +6 2>/dev/null)" ]; then
  "$PY" scripts/audit_text.py check --changed-since 8.days --kind line --kind concept --kind path \
      --kind transition --kind problem | tee "$LOG_DIR/textcheck-last.txt"
  "$PY" scripts/audit_text.py fix --changed-since 8.days --kind line --kind concept --kind path \
      --kind transition --kind problem | tee -a "$LOG_DIR/textcheck-last.txt"
  grep -q "usage limit" "$LOG_DIR/textcheck-last.txt" || touch "$TEXTCHECK_STAMP"
fi
# 3d. Weekly citation refresh: only picks which star the home-page sky map names in each
#     research line. The script itself skips counts younger than six days.
"$PY" scripts/fetch_citations.py | tee "$LOG_DIR/citations-last.txt" || true

"$PY" scripts/validate.py | tail -1

# 4. Published papers and their placements go to main, but only after the same checks a person
#    would run: the tests, a full site build, and the built site's link check.
site_checks() {
  "$PY" -m pytest -q >"$LOG_DIR/pytest-last.txt" 2>&1 || { echo "pytest failed:"; tail -20 "$LOG_DIR/pytest-last.txt"; return 1; }
  (
    cd site
    # node_modules survives `git clean` (it is ignored); reinstall only when the lockfile changes.
    lock_hash="$(shasum package-lock.json | cut -d' ' -f1)"
    if [ ! -d node_modules ] || [ "$(cat node_modules/.lock-hash 2>/dev/null)" != "$lock_hash" ]; then
      npm ci --no-audit --no-fund --loglevel=error && echo "$lock_hash" > node_modules/.lock-hash
    fi
    # build_graph runs with $PY directly: npm's prebuild would use whatever `python3` is on PATH.
    npx astro build >"$LOG_DIR/build-last.txt" 2>&1 && npx pagefind --site dist >>"$LOG_DIR/build-last.txt" 2>&1
  ) || { echo "site build failed:"; tail -20 "$LOG_DIR/build-last.txt"; return 1; }
  "$PY" scripts/check_site.py >"$LOG_DIR/check-site-last.txt" 2>&1 \
    || { echo "site check failed:"; head -20 "$LOG_DIR/check-site-last.txt"; return 1; }
}

CHECKS_FAILED=0
if [ -n "$(git status --porcelain -- data/papers data/lines data/concepts data/paths data/problems data/transitions data/relations data/results data/citations.json content)" ]; then
  n=$(git status --porcelain -- data/papers | grep -c '^??' || true)
  m=$(grep -c '^   applied' "$LOG_DIR/organize-last.txt" || true)
  if [ "$n" -gt 0 ] || [ "$m" -gt 0 ]; then
    msg="Living update: $n new papers, $m placed in the atlas structure"
  else
    msg="Living update: relations, benchmark results and citation counts"
  fi
  "$PY" scripts/build_graph.py >/dev/null
  git add data/papers data/lines data/concepts data/paths data/problems data/transitions data/relations data/results data/citations.json content
  git commit -q -m "$msg"
  save_patch() {
    CHECKS_FAILED=1
    patch="$LOG_DIR/unpushed-$(date +%Y-%m-%d-%H%M).patch"
    git format-patch -1 --stdout > "$patch"
    echo "NOT pushed to main: $1. The commit is saved as $patch;"
    echo "apply it in a working copy (git am < patch) once the problem is fixed."
  }
  # main can move while a run is in progress (someone pushed by hand): take those commits in,
  # re-run the checks on the combined result, and try again. A conflict or a failed push never
  # stops the run, so the queue below is still saved.
  # A push also fails when GitHub cannot be reached; then wait and try again, with no new checks.
  push_main() {
    for attempt in 1 2 3; do
      if git push -q origin main 2>/dev/null; then return 0; fi
      echo "push to main failed (attempt $attempt); looking for newer commits on main"
      scripts/retry.sh "$PUSH_TRIES" "$PUSH_RETRY_WAIT" git fetch -q origin main || { echo "GitHub could not be reached"; return 1; }
      before=$(git rev-parse HEAD)
      if ! git rebase -q origin/main; then git rebase --abort || true; return 2; fi
      [ "$(git rev-parse HEAD)" = "$before" ] && continue   # main had not moved: it was the network
      "$PY" scripts/validate.py | tail -1 && site_checks || return 3
    done
    return 1
  }
  if site_checks; then
    if [ "${NO_PUSH:-0}" = "1" ]; then
      echo "checks passed; NO_PUSH=1, not pushing main: $msg"
    else
      set +e; push_main; rc=$?; set -e
      case "$rc" in
        0) echo "pushed to main: $n new papers, $m placements" ;;
        2) save_patch "it conflicts with newer commits on main" ;;
        3) save_patch "the checks failed after taking in newer commits on main" ;;
        *) save_patch "the push to GitHub failed" ;;
      esac
    fi
  else
    save_patch "the checks above failed"
  fi
fi

# 5. The queue and review logs go to the queue branch (a working area, never merged). main ignores
#    data/monitor, hence -f. This runs even when the checks failed, so the queue is never lost.
git checkout -q -B "$QUEUE_BRANCH"
git add -A -f data/monitor
if ! git diff --cached --quiet; then
  git commit -q -m "Living update queue: $(date +%F)"
fi
if [ "${NO_PUSH:-0}" = "1" ]; then
  echo "NO_PUSH=1, not pushing $QUEUE_BRANCH"
else
  scripts/retry.sh "$PUSH_TRIES" "$PUSH_RETRY_WAIT" git push -q -f origin "$QUEUE_BRANCH" || { echo "queue push failed"; CHECKS_FAILED=1; }
fi
git checkout -q main
echo "=== done $(now) ==="
[ "$CHECKS_FAILED" = "0" ]   # a failed pre-push check marks the run FAILED (status file + notification)
