"""
Record which earlier atlas papers a paper builds on, improves, or challenges (D037).

Paper pages show "Builds on" and "Built on by" from data/relations/. Those edges were seeded by
hand for a few dozen papers and nothing maintained them. This step proposes them from the paper's
own text, and keeps only what the text itself states:

  1. Candidates: earlier atlas papers that the fetched full text mentions, by short name (whole
     word) or by title (as in its reference list). Papers its atlas entry also names come first.
  2. Claude (Sonnet) sees the passages around those mentions and proposes typed relations, each
     with an exact quote as evidence.
  3. A proposal whose quote is not, character for character after whitespace normalization, in the
     fetched text is dropped mechanically.
  4. Claude (Haiku) judges whether each surviving quote supports that relation to that paper.
  5. Passing edges are written to data/relations/generated.yaml, never duplicating an edge that
     already exists between the two papers, and kept only if the atlas still validates.

Every decision is logged in data/monitor/relate/<paper>.json, and a logged paper is not
reconsidered: "built on by" for an older paper comes from the newer papers' own runs.

Usage:  python -m pipeline.relate [--max N] [--only PAPER_ID ...] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import yaml

from . import config

PROPOSER = os.environ.get("RELATE_MODEL") or "sonnet"
JUDGE = os.environ.get("RELATE_JUDGE_MODEL") or "haiku"
MAX_PER_DAY = int(os.environ.get("RELATE_MAX_PER_DAY") or 5)
MAX_CANDIDATES = 25
SNIPPETS_PER_CANDIDATE = 2
SNIPPET_RADIUS = 450
MIN_QUOTE = 40
LOG_DIR = config.DATA / "monitor" / "relate"
OUT = config.DATA / "relations" / "generated.yaml"
TYPES = ["builds_on", "improves", "challenges", "replaces", "combines", "competes_with",
         "uses_representation_from", "uses_objective_from", "uses_architecture_from"]


# --------------------------------------------------------------------------- text helpers

def norm(s: str) -> str:
    """Whitespace and typographic punctuation normalized, so a quote matches its source."""
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-").replace(" ", " ").replace("ﬁ", "fi")
    return re.sub(r"\s+", " ", s).strip()


def aliases(p: dict) -> list[str]:
    """Names a paper is cited by in text: its short name and the parts of a compound short name."""
    short = str(p.get("short") or "")
    parts = [short] + re.split(r"\s*/\s*|\s*\(|\)\s*|\s+\+\s+", short)
    out = []
    for a in parts:
        a = a.strip(" ()")
        if len(a) >= 3 and not a.lower().endswith("et al.") and a not in out:
            out.append(a)
    return out


def mentions(text: str, p: dict) -> list[int]:
    """Offsets where the text names paper p: a whole-word short name, or its title."""
    hits = []
    for a in aliases(p):
        hits += [m.start() for m in re.finditer(r"(?<![\w-])" + re.escape(a) + r"(?![\w-])", text)]
    title = norm(str(p.get("title") or "")).lower()
    if len(title) >= 20:
        i = text.lower().find(title)
        if i >= 0:
            hits.append(i)
    return sorted(set(hits))


def candidates(paper: dict, papers: dict[str, dict], text: str) -> list[dict]:
    """Earlier atlas papers the text mentions, those its entry also names first."""
    entry_text = json.dumps(paper.get("explained") or {}, ensure_ascii=False) + str(paper.get("summary") or "")
    mine = str(paper.get("date") or "9999")
    out = []
    for qid, q in papers.items():
        if qid == paper["id"] or str(q.get("date") or "9999") > mine:
            continue
        hits = mentions(text, q)
        if not hits:
            continue
        in_entry = any(re.search(r"(?<![\w-])" + re.escape(a) + r"(?![\w-])", entry_text) for a in aliases(q))
        out.append({"id": qid, "hits": hits, "in_entry": in_entry})
    out.sort(key=lambda c: (not c["in_entry"], -len(c["hits"])))
    return out[:MAX_CANDIDATES]


def snippets(text: str, hits: list[int]) -> list[str]:
    out, last = [], -10 ** 9
    for h in hits:
        if h - last < SNIPPET_RADIUS:
            continue
        out.append(text[max(0, h - SNIPPET_RADIUS):h + SNIPPET_RADIUS])
        last = h
        if len(out) == SNIPPETS_PER_CANDIDATE:
            break
    return out


def quote_ok(quote: str, ntext: str) -> bool:
    q = norm(quote)
    return len(q) >= MIN_QUOTE and q in ntext


# --------------------------------------------------------------------------- existing edges

def existing_pairs() -> set[tuple[str, str]]:
    pairs = set()
    for f in (config.DATA / "relations").glob("*.yaml"):
        for e in yaml.safe_load(f.read_text()) or []:
            pairs.add((e["from"], e["to"]))
            pairs.add((e["to"], e["from"]))
    return pairs


# --------------------------------------------------------------------------- models

PROPOSAL_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["relations"],
    "properties": {
        "relations": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["to", "type", "quote", "confidence"],
                "properties": {
                    "to": {"type": "string"},
                    "type": {"type": "string", "enum": TYPES},
                    "quote": {"type": "string"},
                    "confidence": {"type": "string", "enum": ["high", "medium"]},
                },
            },
        },
    },
}

SYSTEM = """You record how one research paper relates to earlier papers in a research atlas.
You get the paper's atlas entry and, for each earlier atlas paper its text mentions, the passages
where it is mentioned. Propose only relations the paper's own text states, each with an exact
quote copied character for character from a passage (at least one full clause, at most two
sentences). Never paraphrase inside a quote and never join text from two places.

Relation types, read as "<this paper> <type> <earlier paper>":
- builds_on: starts from it, extends or adopts its method as the base.
- improves: proposes changes that fix or beat it on its own terms.
- challenges: argues it is wrong, limited, or unnecessary, with evidence.
- replaces: swaps it out for a different component in the same role.
- combines: merges it with another approach.
- competes_with: an alternative compared against it head to head.
- uses_representation_from / uses_objective_from / uses_architecture_from: reuses its latent space
  or encoder, its training objective, or its network design.

Skip papers that are only listed among related work, used only as a baseline row without a
stated relation, or cited for a dataset or metric. Few strong relations beat many weak ones:
at most six, often fewer, and an empty list is a good answer."""

JUDGE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["verdicts"],
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["index", "supported", "reason"],
                "properties": {
                    "index": {"type": "integer"},
                    "supported": {"type": "boolean"},
                    "reason": {"type": "string"},
                },
            },
        },
    },
}

JUDGE_SYSTEM = """You check relation claims between research papers. For each numbered claim you
get: the citing paper, the relation type, the earlier paper (title and short name), the quote
offered as evidence, and the passage around the quote. `supported` is true only if the quote,
read in its passage, is about that earlier paper (named, or clearly referred to by its citation)
and states that relation, at the strength the type implies. A quote about a different paper, a
generic related-work mention, or a weaker relation than claimed is not supported."""


def _claude(system: str, stdin: str, prompt: str, schema: dict, model: str) -> dict:
    from .llm_cli import claude_json
    return claude_json(system, stdin, prompt + " Everything you need is on stdin.", schema, model=model)


def propose(stdin: str) -> dict:
    return _claude(SYSTEM, stdin, "Propose this paper's relations to the earlier papers.", PROPOSAL_SCHEMA,
                   PROPOSER)


def judge(stdin: str) -> dict:
    return _claude(JUDGE_SYSTEM, stdin, "Judge each claim.", JUDGE_SCHEMA, JUDGE)


# --------------------------------------------------------------------------- one paper

def context(paper: dict, papers: dict, cands: list[dict], text: str) -> str:
    out = [f"<paper id='{paper['id']}'>\nTitle: {paper.get('title')}\nShort: {paper.get('short')}\n"
           f"Date: {paper.get('date')}\nSummary: {paper.get('summary', '')}\n</paper>\n"]
    for c in cands:
        q = papers[c["id"]]
        out.append(f"<earlier id='{c['id']}'>\nTitle: {q.get('title')}\nShort: {q.get('short')}\n"
                   f"Date: {q.get('date')}\nNamed in this paper's atlas entry: {'yes' if c['in_entry'] else 'no'}")
        for s in snippets(text, c["hits"]):
            out.append(f"<passage>\n{s}\n</passage>")
        out.append("</earlier>\n")
    return "\n".join(out)


def passage_around(text: str, quote: str) -> str:
    """The original text around a verified quote, for the judge."""
    ntext = norm(text)
    i = ntext.find(norm(quote))
    return ntext[max(0, i - 500):i + len(norm(quote)) + 500] if i >= 0 else ""


def relate_one(pid: str, papers: dict, text: str, dry_run: bool = False) -> dict:
    paper = papers[pid]
    log = {"paper": pid, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "models": {"proposer": PROPOSER, "judge": JUDGE}, "steps": []}
    cands = candidates(paper, papers, text)
    log["candidates"] = [c["id"] for c in cands]
    have = existing_pairs()
    kept: list[dict] = []
    if cands:
        prop = propose(context(paper, papers, cands, text))
        log["steps"].append({"step": "propose", "output": prop})
        ntext, allowed = norm(text), {c["id"] for c in cands}
        survivors, dropped = [], []
        for r in prop["relations"]:
            why = None
            if r["to"] not in allowed:
                why = "target not among the candidates"
            elif not quote_ok(r["quote"], ntext):
                why = "quote not found verbatim in the paper text"
            elif (pid, r["to"]) in have or any(s["to"] == r["to"] for s in survivors):
                why = "an edge between these papers already exists"
            (dropped if why else survivors).append({**r, **({"why": why} if why else {})})
        log["dropped"] = dropped
        if survivors:
            claims = []
            for i, r in enumerate(survivors):
                q = papers[r["to"]]
                claims.append(f"<claim index='{i}'>\nCiting paper: {paper.get('title')}\nRelation: {r['type']}\n"
                              f"Earlier paper: {q.get('title')} (short name: {q.get('short')})\n"
                              f"Quote: {r['quote']}\nPassage: {passage_around(text, r['quote'])}\n</claim>")
            verdict = judge("\n".join(claims))
            log["steps"].append({"step": "judge", "output": verdict})
            ok = {v["index"] for v in verdict["verdicts"] if v["supported"]}
            kept = [r for i, r in enumerate(survivors) if i in ok]
            log["rejected_by_judge"] = [r for i, r in enumerate(survivors) if i not in ok]
    edges = [{"from": pid, "to": r["to"], "type": r["type"], "evidence": f"“{norm(r['quote'])}”",
              "confidence": r["confidence"], "added_by": "pipeline", "status": "verified"} for r in kept]
    log["edges"] = edges
    outcome = "no-change" if not edges else ("applied (dry run)" if dry_run else None)
    if outcome is None:
        before = OUT.read_text() if OUT.exists() else None
        current = (yaml.safe_load(before) if before else None) or []
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(yaml.safe_dump(current + edges, sort_keys=False, allow_unicode=True, width=100))
        from .organize import validates
        good, out = validates()
        if good:
            outcome = "applied"
        else:
            if before is None:
                OUT.unlink()
            else:
                OUT.write_text(before)
            outcome, log["error"] = "reverted", out[-500:]
    log["outcome"] = outcome
    if not dry_run:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        (LOG_DIR / f"{pid}.json").write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n")
    return log


def todo(papers: dict, only: list[str] | None = None) -> list[str]:
    if only:
        return [p for p in only if p in papers]
    ids = [p for p in papers if not (LOG_DIR / f"{p}.json").exists()]
    return sorted(ids, key=lambda p: str(papers[p].get("date") or ""), reverse=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=MAX_PER_DAY)
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    from .llm_cli import UsageLimit, available
    from .sources import fetch
    if available():
        print("Relating skipped: claude not installed.")
        return 0
    os.environ.setdefault("CLAUDE_EFFORT", "medium")
    papers = {f.stem: yaml.safe_load(f.read_text()) or {} for f in sorted((config.DATA / "papers").glob("*.yaml"))}
    papers = {p.get("id", k): p for k, p in papers.items()}
    queue = todo(papers, args.only)
    print(f"Relate: {len(queue)} papers without relation decisions; doing {min(len(queue), args.max)}.")
    added = 0
    for pid in queue[:args.max]:
        try:
            src = fetch(str(papers[pid].get("arxiv") or ""), str(papers[pid].get("abstract") or ""))
            log = relate_one(pid, papers, src.text, args.dry_run)
        except UsageLimit as e:
            print(f"   {pid}: stopped, usage limit reached; the rest wait for the next run. {str(e)[:160]}")
            return 3
        except Exception as e:  # noqa: BLE001 - one paper must not stop the run
            print(f"   {pid}: error {type(e).__name__}: {str(e)[:200]}")
            continue
        added += len(log["edges"]) if log["outcome"] == "applied" else 0
        print(f"   {pid}: {log['outcome']}, {len(log['edges'])} edges from {len(log['candidates'])} candidates")
    print(f"Relate: {added} edges added.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
