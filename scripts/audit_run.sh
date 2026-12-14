#!/usr/bin/env bash
# Audit phase 4 driver: correctness check, then fix, tier by tier. Resumable: both steps skip
# papers already done. Exits 75 if a usage limit stopped it (re-run the same command later).
set -uo pipefail
cd "$(dirname "$0")/.."
NVM_BIN="$(ls -d "$HOME"/.nvm/versions/node/*/bin 2>/dev/null | tail -1 || true)"
export PATH="$HOME/.local/bin:${NVM_BIN:+$NVM_BIN:}/opt/homebrew/bin:/usr/local/bin:$PATH"
PY="${PYTHON:-python3.12}"
LOG="docs/audit/run.log"
if [ "${PHASE:-4}" = "5" ]; then
  for step in "scripts/audit_text.py check --workers 3" "scripts/audit_text.py fix --workers 2"; do
    echo "=== $(date -u +%FT%TZ) $step" | tee -a "$LOG"
    out=$("$PY" $step 2>&1); echo "$out" | tee -a "$LOG"
    if echo "$out" | grep -q "usage limit reached"; then echo "STOPPED: usage limit" | tee -a "$LOG"; exit 75; fi
  done
  echo "=== $(date -u +%FT%TZ) phase 5 done" | tee -a "$LOG"; exit 0
fi
for tier in ${TIERS:-landmark core strong-followup emerging watchlist}; do
  for step in "scripts/audit_papers.py --check correctness --tier $tier --workers 3" \
              "scripts/audit_fix.py --tier $tier --workers 2"; do
    echo "=== $(date -u +%FT%TZ) $step" | tee -a "$LOG"
    out=$("$PY" $step 2>&1); echo "$out" | tee -a "$LOG"
    if echo "$out" | grep -q "usage limit reached"; then echo "STOPPED: usage limit" | tee -a "$LOG"; exit 75; fi
  done
done
echo "=== $(date -u +%FT%TZ) all tiers done" | tee -a "$LOG"
