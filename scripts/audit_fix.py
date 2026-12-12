#!/usr/bin/env python3
"""
Audit phase 4, the fix step: correct an existing entry's explanation from the paper's full text.

For each paper that has a correctness finding file (docs/audit/papers/<id>.correctness.json):
  1. Sonnet revises `summary` and `explained` from the full text and the findings, changing only
     what the findings require, and says for each finding whether it fixed or rejected it
  2. Haiku re-runs the correctness checklist on the revision
  3. if findings remain, one more revision and re-check
  4. the re-check grades each finding `error` (a wrong number, wrong mechanism, or an unsupported
     or contradicted fact) or `nuance` (hedging, completeness, framing). The revision is written
     once no `error` remains; nuances are logged for Opus. Re-checks always find something new,
     so a count of findings is not a usable gate (learned on flow matching and CFG).
     If errors remain after two rounds, nothing is written and the paper goes to the Opus list.
Tier, lines, sections, venue and links are never touched. Every step is logged in
docs/audit/papers/<id>.fix.json; a paper with a fix log is skipped, so runs can resume.

    python3 scripts/audit_fix.py --tier landmark --max 5
    python3 scripts/audit_fix.py --ids dit-2023 cfg-2022
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import config, curate, judges, sources  # noqa: E402
from pipeline.llm_cli import UsageLimit, claude_json  # noqa: E402

OUT = ROOT / "docs" / "audit" / "papers"
REVISE_MODEL = os.environ.get("AUDIT_REVISE_MODEL") or "sonnet"
CHECK_MODEL = os.environ.get("AUDIT_CHECK_MODEL") or judges.JUDGE_MODEL
SEVERITY_NOTE = """

For this check, also grade each finding's `severity`:
- `error`: a number that differs from the paper, a mechanism described wrongly (trained vs frozen,
  conditional vs unconditional, the wrong objective), a fact the paper does not support, or a claim
  the paper contradicts.
- `nuance`: the draft is not wrong but could hedge more, be more complete, or frame something better.
A sentence in `why_it_matters` that begins "In this atlas" and names later papers is the atlas's
own cross-reference, allowed by the atlas's rules even though the paper cannot mention later work:
do not report it, unless it misdescribes this paper."""
CHECK_SCHEMA = json.loads(json.dumps(judges.JUDGE_SCHEMA))
_item = CHECK_SCHEMA["properties"]["findings"]["items"]
_item["required"] = _item["required"] + ["severity"]
_item["properties"]["severity"] = {"type": "string", "enum": ["error", "nuance"]}
TIER_ORDER = ["landmark", "core", "strong-followup", "emerging", "watchlist"]

REVISE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["summary", "explained", "changes"],
    "properties": {
        "summary": {"type": "string"},
        "explained": {"type": "object", "additionalProperties": False,
                      "required": curate.EXPLAINED_FIELDS,
                      "properties": {f: {"type": "string"} for f in curate.EXPLAINED_FIELDS}},
        "changes": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["finding", "action", "why"],
            "properties": {"finding": {"type": "string"},
                           "action": {"type": "string", "enum": ["fixed", "rejected"]},
                           "why": {"type": "string"}}}},
    },
}

SYSTEM = """You maintain entries in the Generative Vision Atlas, a research map of image generation that
will also be used as source material for teaching videos. An independent fact-checker compared an
existing entry with the paper's full text and listed findings. Revise the entry.

Rules:
- For each finding, check it against the paper text. If the paper supports the finding, fix the
  entry. If the paper supports the original wording, keep it and say why (action `rejected`).
- Numbers are copied exactly from the paper, with the model variant, baseline, setting and any
  caveat the paper attaches (seeds, unmatched compute, different data, internal benchmark, which
  table or column).
- Concepts must be described as the paper describes them: what is trained or frozen at each stage,
  conditional or unconditional, what the objective is.
- `before` may describe earlier work only as the paper's own text describes it.
- `limitations` holds what the paper concedes. The atlas's own observations are allowed only if
  labelled as such ("The atlas notes that...").
- Influence claims (later work built on this paper) may appear only in `why_it_matters`, phrased
  as the atlas's view ("In this atlas, ..."), and may name only papers from <atlas_papers>. Remove
  any other claim about later adoption.
- Change only what the findings require. Fields with no finding are returned word for word. Keep
  the style: plain prose, no lists, no markdown, about the same length.
- Return `summary`, all seven `explained` fields, and one `changes` item per finding."""


def atlas_papers() -> str:
    out = []
    for f in sorted((config.DATA / "papers").glob("*.yaml")):
        d = yaml.safe_load(f.read_text()) or {}
        out.append(f"{d.get('short') or d['id']} ({str(d.get('date', ''))[:4]})")
    return ", ".join(out)


def entry_of(p: dict) -> dict:
    ex = {k: v for k, v in (p.get("explained") or {}).items() if k in curate.EXPLAINED_FIELDS}
    return {"summary": p.get("summary", ""), "explained": ex}


def revise(text: str, entry: dict, findings: list, papers: str) -> dict:
    stdin = (f"<paper>\n{text}\n</paper>\n\n<atlas_papers>\n{papers}\n</atlas_papers>\n\n"
             f"<entry>\n{json.dumps(entry, indent=2, ensure_ascii=False)}\n</entry>\n\n"
             f"<findings>\n{json.dumps(findings, indent=2, ensure_ascii=False)}\n</findings>")
    return claude_json(SYSTEM, stdin, "Revise the entry as instructed. Everything is on stdin.",
                       REVISE_SCHEMA, model=REVISE_MODEL)


def check(text: str, entry: dict) -> dict:
    stdin = f"<paper>\n{text}\n</paper>\n\n<draft>\n{json.dumps(entry, indent=2, ensure_ascii=False)}\n</draft>"
    return claude_json(judges.prompt("correctness") + SEVERITY_NOTE, stdin,
                       "Judge the draft as instructed. Everything you need is on stdin.",
                       CHECK_SCHEMA, model=CHECK_MODEL)


def write_entry(pid: str, entry: dict) -> None:
    f = config.DATA / "papers" / f"{pid}.yaml"
    d = yaml.safe_load(f.read_text())
    d["summary"] = entry["summary"].strip()
    depth = (d.get("explained") or {}).get("depth", "full-text")
    d["explained"] = {**{k: entry["explained"][k].strip() for k in curate.EXPLAINED_FIELDS}, "depth": depth}
    st = d.setdefault("status", {})
    st["verified_on"] = date.today().isoformat()
    st["verified_by"] = f"audit {date.today().isoformat()}: {REVISE_MODEL} revised from full text, {CHECK_MODEL} re-checked"
    f.write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True, width=100))


def fix_one(p: dict, papers: str, dry_run: bool = False) -> dict:
    pid = p["id"]
    first = json.loads((OUT / f"{pid}.correctness.json").read_text())
    log = {"paper": pid, "tier": p.get("tier"), "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "revise_model": REVISE_MODEL, "check_model": CHECK_MODEL, "rounds": []}
    if first.get("verdict") == "pass" or not first.get("findings"):
        log.update(outcome="no findings", written=False)
        return log
    src = sources.fetch(str(p["arxiv"]), p.get("abstract", ""))
    log["depth"] = src.depth
    entry, findings = entry_of(p), first["findings"]
    for rnd in (1, 2):
        rev = revise(src.text, entry, findings, papers)
        entry = {"summary": rev["summary"], "explained": rev["explained"]}
        chk = check(src.text, entry)
        log["rounds"].append({"revision": rev, "check": chk})
        findings = chk["findings"]
        errors = [f for f in findings if f.get("severity") == "error"]
        if not errors:
            break
        findings = errors  # the next revision works on the errors only
    ok = not [f for f in chk["findings"] if f.get("severity") == "error"]
    log.update(outcome="written" if ok else "needs-opus", left=findings, written=ok and not dry_run)
    if ok and not dry_run:
        write_entry(pid, entry)
    return log


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", action="append", default=[])
    ap.add_argument("--ids", nargs="*", default=[])
    ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    papers = [yaml.safe_load(f.read_text()) for f in sorted((config.DATA / "papers").glob("*.yaml"))]
    papers.sort(key=lambda p: TIER_ORDER.index(p.get("tier")) if p.get("tier") in TIER_ORDER else 9)
    if args.tier:
        papers = [p for p in papers if p.get("tier") in args.tier]
    if args.ids:
        papers = [p for p in papers if p["id"] in args.ids]
    todo = [p for p in papers if p.get("arxiv") and (OUT / f"{p['id']}.correctness.json").exists()
            and not (OUT / f"{p['id']}.fix.json").exists()]
    if args.max:
        todo = todo[: args.max]
    print(f"fix: {len(todo)} to do (revise {REVISE_MODEL}, check {CHECK_MODEL})")
    names = atlas_papers()
    stop = False

    def work(p):
        nonlocal stop
        if stop:
            return
        try:
            log = fix_one(p, names, args.dry_run)
        except UsageLimit as e:
            stop = True
            print(f"usage limit reached; stopping. Resume later with the same command. ({str(e)[:120]})")
            return
        except Exception as e:  # noqa: BLE001
            print(f"  {p['id']}: error {type(e).__name__}: {str(e)[:200]}")
            return
        if not args.dry_run:
            (OUT / f"{p['id']}.fix.json").write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n")
        print(f"  {p['id']:34} {log['outcome']:12} rounds={len(log['rounds'])} left={len(log.get('left', []))}")

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(work, todo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
