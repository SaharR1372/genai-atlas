#!/usr/bin/env python3
"""Correct status.verified_by on published papers whose curation log shows the Claude fallback
reviewed them, not GPT (D032). Reads data/monitor/curation/*.json; edits only the verified_by line.

    python scripts/correct_reviewer_labels.py          # list what would change
    python scripts/correct_reviewer_labels.py --apply  # rewrite those lines
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.curate import reviewer_label  # noqa: E402


def main() -> int:
    apply = "--apply" in sys.argv
    changed = 0
    for f in sorted((ROOT / "data/monitor/curation").glob("*.json")):
        try:
            log = json.loads(f.read_text())
        except (ValueError, OSError):
            continue
        pid = log.get("paper_id") if isinstance(log, dict) else None
        if not pid:
            continue
        models = [r["output"].get("model", "") for r in log.get("rounds", [])
                  if r.get("step", "").startswith("gpt-review") and isinstance(r.get("output"), dict)]
        if not any(m.startswith("claude") for m in models):
            continue
        p = ROOT / "data/papers" / f"{pid}.yaml"
        if not p.exists():
            continue
        text = p.read_text()
        new = re.sub(r"(verified_by: '?pipeline \(Claude \w+ drafted, )GPT via Codex checked\)",
                     lambda m: m.group(1) + reviewer_label(models) + ")", text, count=1)
        if new != text:
            changed += 1
            print(f"{pid}: {reviewer_label(models)}")
            if apply:
                p.write_text(new)
    print(f"{changed} entries {'corrected' if apply else 'to correct (run with --apply)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
