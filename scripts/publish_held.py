#!/usr/bin/env python3
"""
Publish a held curation candidate after Opus resolved the reviewers' last points (D029, D031).

Takes the last Claude draft from the candidate's curation log, applies exact text edits
(each `old` must occur once in the named field), builds the entry exactly as the pipeline does,
and keeps it only if scripts/validate.py passes. The edits and the reason are appended to the
curation log, so the trail shows what Opus changed after GPT's last review.

    python scripts/publish_held.py <candidate> edits.json
    edits.json: {"reason": "...", "edits": [{"field": "explained.idea", "old": "...", "new": "..."}]}
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import config, curate, sources  # noqa: E402


def last_draft(log: dict) -> dict:
    drafts = [r["output"] for r in log["rounds"] if r["step"].startswith("claude-") and r["step"] != "claude-final"]
    return json.loads(json.dumps(drafts[-1]))


def apply(draft: dict, edits: list[dict]) -> dict:
    for e in edits:
        *path, key = e["field"].split(".")
        obj = draft
        for p in path:
            obj = obj[p]
        text = obj[key]
        if isinstance(text, list):  # e.g. lines: replace the whole list
            obj[key] = e["new"]
            continue
        if text.count(e["old"]) != 1:
            raise ValueError(f"{e['field']}: old text must occur exactly once: {e['old'][:80]!r}")
        obj[key] = text.replace(e["old"], e["new"])
    return draft


def publish(candidate: str, spec: dict) -> str:
    cand = config.CANDIDATES / f"{candidate}.yaml"
    logf = curate.LOG_DIR / f"{candidate}.json"
    doc = yaml.safe_load(cand.read_text())
    log = json.loads(logf.read_text())
    draft = apply(last_draft(log), spec["edits"])
    meta = {"title": doc["title"], "arxiv": str(doc["arxiv"]), "authors": doc.get("authors") or [],
            "date": str(doc.get("date") or "")}
    src = sources.Source(text="", depth=log.get("depth", "full-text"), origin=log.get("source", ""))
    entry = curate.build_entry(meta, draft, src, doc.get("summary", ""))
    entry["status"]["verified_by"] += "; held, resolved and published by Opus"
    target = config.DATA / "papers" / f"{entry['id']}.yaml"
    if target.exists():
        raise FileExistsError(target)
    target.write_text(yaml.safe_dump(entry, sort_keys=False, allow_unicode=True, width=100))
    ok, out = curate.validates()
    if not ok:
        target.unlink()
        raise RuntimeError("entry failed validation: " + out[-600:])
    log["rounds"].append({"step": "opus-resolve", "output": spec,
                          "on": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    log.update(outcome="published", reason="held; resolved by Opus: " + spec["reason"], paper_id=entry["id"])
    logf.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n")
    cand.unlink()
    return entry["id"]


if __name__ == "__main__":
    print(publish(sys.argv[1], json.loads(Path(sys.argv[2]).read_text())))
