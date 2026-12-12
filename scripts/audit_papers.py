#!/usr/bin/env python3
"""
Audit phases 3 and 4: run a judge checklist over existing atlas papers. Findings only; never edits.

    python3 scripts/audit_papers.py --check placement              # every paper not yet audited
    python3 scripts/audit_papers.py --check correctness --tier landmark --max 10
    python3 scripts/audit_papers.py --check correctness --ids dit-2023 sd3-2024 --model sonnet

Results go to docs/audit/papers/<id>.<check>.json; a paper with a result is skipped, so a run
can stop at any point (a usage limit stops it cleanly) and resume. The checklists are the judge
prompts in pipeline/judge_prompts/ (written by Opus, applied here by a cheaper model, D029).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import config, curate, judges, sources  # noqa: E402
from pipeline.llm_cli import UsageLimit, claude_json  # noqa: E402

OUT = ROOT / "docs" / "audit" / "papers"
TIER_ORDER = ["landmark", "core", "strong-followup", "emerging", "watchlist"]

AUDIT_NOTE = """This is an audit of an entry already in the atlas, not a new draft. Two differences:
- Tiers `landmark` and `core` are allowed here. `landmark`: changed what the field does (a viewer
  of an explainer series must meet it). `core`: a paper a newcomer to its line must know. Use the
  venue and citation record given below as evidence; a paper under a year old with few citations
  can be `emerging` or `strong-followup` at most unless it is a major system report.
- The atlas owner's selection rule: a paper that is small, not from a strong venue (NeurIPS, ICML,
  ICLR, CVPR, ICCV, ECCV, TPAMI, TMLR, Nature/Science; MICCAI, TMI, MedIA for medical) and cannot be
  placed cleanly should be removed. If that applies, give verdict `reject` and say why.
Also check: is the paper in an `arc` (narrative spine) of a line it does not list, or the reverse?"""


def load_inventory() -> dict:
    f = ROOT / "docs" / "audit" / "inventory.csv"
    return {r["id"]: r for r in csv.DictReader(open(f))} if f.exists() else {}


def as_draft(p: dict) -> dict:
    ex = dict(p.get("explained") or {})
    ex.pop("depth", None)
    return {"short": p.get("short", ""), "tier": p.get("tier"), "sections": p.get("sections") or [],
            "lines": p.get("lines") or [], "orgs": p.get("orgs") or [], "summary": p.get("summary", ""),
            "explained": ex}


def arc_membership(pid: str) -> list[str]:
    out = []
    for f in (config.DATA / "lines").glob("*.yaml"):
        d = yaml.safe_load(f.read_text()) or {}
        for a in d.get("arc") or []:
            if a.get("paper") == pid:
                out.append(f"{d['id']} (role {a.get('role')})")
    return out


def run_one(check: str, p: dict, inv: dict, lines: list[dict], model: str) -> dict:
    draft = as_draft(p)
    meta = inv.get(p["id"], {})
    facts = (f"Venue: {(p.get('venue') or {}).get('name', '?')}. Semantic Scholar: "
             f"{meta.get('citations') or '?'} citations, {meta.get('s2_venue') or 'no venue'}. "
             f"Date: {p.get('date')}. In the arcs of: {', '.join(arc_membership(p['id'])) or 'none'}.")
    entry = json.dumps(judges._entry_only(draft), indent=2, ensure_ascii=False)
    if check == "placement":
        stdin = (f"<audit>\n{AUDIT_NOTE}\n{facts}\n</audit>\n\n<abstract>\n{p.get('abstract', '')}\n"
                 f"</abstract>\n\n<draft>\n{entry}\n</draft>\n\n<atlas>\n{judges.line_context(draft, lines)}\n</atlas>")
        depth = "abstract"
    elif check == "correctness":
        src = sources.fetch(str(p["arxiv"]), p.get("abstract", "")) if p.get("arxiv") else None
        if src is None:
            return {"skipped": "no arXiv id; check by hand"}
        stdin = f"<paper>\n{src.text}\n</paper>\n\n<draft>\n{entry}\n</draft>"
        depth = f"{src.depth}{' (truncated)' if src.truncated else ''}"
    else:
        raise ValueError(check)
    r = claude_json(judges.prompt(check), stdin,
                    "Judge the entry as instructed. Everything you need is on stdin.",
                    judges.JUDGE_SCHEMA, model=model)
    r.update(paper=p["id"], tier=p.get("tier"), check=check, model=model, depth=depth,
             at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    return r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", choices=["placement", "correctness"], required=True)
    ap.add_argument("--tier", action="append", default=[])
    ap.add_argument("--ids", nargs="*", default=[])
    ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--model", default=judges.JUDGE_MODEL)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--redo", action="store_true")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    inv, lines = load_inventory(), curate.load_lines()
    papers = [yaml.safe_load(f.read_text()) for f in sorted((config.DATA / "papers").glob("*.yaml"))]
    papers.sort(key=lambda p: TIER_ORDER.index(p.get("tier")) if p.get("tier") in TIER_ORDER else 9)
    if args.tier:
        papers = [p for p in papers if p.get("tier") in args.tier]
    if args.ids:
        papers = [p for p in papers if p["id"] in args.ids]
    suffix = "" if args.model == judges.JUDGE_MODEL else f".{args.model}"
    todo = [p for p in papers if args.redo or not (OUT / f"{p['id']}.{args.check}{suffix}.json").exists()]
    if args.max:
        todo = todo[: args.max]
    print(f"{args.check} on {args.model}: {len(todo)} to do")

    stop = False

    def work(p):
        nonlocal stop
        if stop:
            return
        try:
            r = run_one(args.check, p, inv, lines, args.model)
        except UsageLimit as e:
            stop = True
            print(f"usage limit reached; stopping. Resume later with the same command. ({str(e)[:120]})")
            return
        except Exception as e:  # noqa: BLE001 - log and move on
            print(f"  {p['id']}: error {type(e).__name__}: {str(e)[:200]}")
            return
        (OUT / f"{p['id']}.{args.check}{suffix}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n")
        print(f"  {p['id']:34} {r.get('verdict', r.get('skipped')):6} {len(r.get('findings', []))} findings")

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(work, todo))
    done = len(list(OUT.glob(f"*.{args.check}{suffix}.json")))
    print(f"done: {done} {args.check} results on disk")
    return 0


if __name__ == "__main__":
    sys.exit(main())
