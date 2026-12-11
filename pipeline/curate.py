"""
Automatic curation: turn queued candidates into verified atlas entries, with two models
checking each other (D026).

For each candidate, highest score first:
  1. fetch the full text (pipeline.sources)
  2. Claude drafts the entry from that text, or rejects the paper as out of scope
  3. GPT fact-checks the draft against the same text           (review round 1)
  4. Claude revises to answer every issue GPT raised, or rejects
  5. GPT checks again                                           (review round 2)
  6. only an `approve` from GPT, after Claude's own include, publishes the entry, and
     only if scripts/validate.py still passes with it in place

Outcomes: `published` (written to data/papers/, candidate deleted), `rejected` (candidate
deleted, reason logged), `held` (still disputed after the last round; left in the queue,
marked, and not retried automatically). Every round is logged to
data/monitor/curation/<candidate>.json so any entry can be audited later.

    python -m pipeline.curate                # up to CURATE_MAX_PER_RUN candidates
    python -m pipeline.curate --max 2        # fewer, e.g. to test
    python -m pipeline.curate --dry-run      # run the models, write nothing

Needs ANTHROPIC_API_KEY and OPENAI_API_KEY; without both it exits cleanly and does nothing.
Automation never assigns `landmark` or `core` and never edits a line's arc: those stay
with review sessions (D007).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timezone

import yaml

from . import config, review_gpt, sources

CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL") or "claude-sonnet-5-5"
REVIEW_ROUNDS = 2
AUTO_TIERS = ["strong-followup", "emerging", "watchlist"]
SECTIONS = ["generation", "rae", "editing", "unified", "vfm", "vlm", "medical"]
EXPLAINED_FIELDS = ["before", "problem", "idea", "method", "evidence", "limitations", "why_it_matters"]
LOG_DIR = config.DATA / "monitor" / "curation"


# --------------------------------------------------------------------------- atlas context

def load_lines() -> list[dict]:
    out = []
    for f in sorted((config.DATA / "lines").glob("*.yaml")):
        d = yaml.safe_load(f.read_text()) or {}
        out.append({"id": d["id"], "name": d.get("name", ""), "one_line": d.get("one_line", ""),
                    "sections": d.get("sections", []), "status": d.get("status", "")})
    return out


def draft_schema(line_ids: list[str]) -> dict:
    explained = {f: {"type": "string"} for f in EXPLAINED_FIELDS}
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["decision", "reason", "short", "tier", "sections", "lines", "orgs",
                     "summary", "explained"],
        "properties": {
            "decision": {"type": "string", "enum": ["include", "reject"]},
            "reason": {"type": "string"},
            "short": {"type": "string"},
            "tier": {"type": "string", "enum": AUTO_TIERS},
            "sections": {"type": "array", "items": {"type": "string", "enum": SECTIONS}},
            "lines": {"type": "array", "items": {"type": "string", "enum": line_ids}},
            "orgs": {"type": "array", "items": {"type": "string"}},
            "summary": {"type": "string"},
            "explained": {"type": "object", "additionalProperties": False,
                          "required": EXPLAINED_FIELDS, "properties": explained},
        },
    }


def system_prompt(lines: list[dict]) -> str:
    line_list = "\n".join(
        f"- {l['id']} ({', '.join(l['sections'])}; {l['status']}): {l['name']}. {l['one_line']}"
        for l in lines
    )
    return f"""You write entries for the Generative Vision Atlas, a curated research map of image
generation and editing, the latent representations and tokenizers behind them, unified
understanding-and-generation models, the vision foundation models and VLMs they build on, and
medical image generation, 2023 onward. Video, 3D, audio, and LLM-agent work are out of scope.

You are given one paper's text. Decide whether it belongs, and if so write its entry.

Hard rules:
- Every claim must come from the paper text provided. No outside knowledge, no inference about
  affiliations, code release, or results the text does not state. If the text does not say it,
  leave it out.
- Numbers are copied exactly, with their baseline and setting.
- Do not overstate. Report what the paper shows, at the strength it shows it.
- `orgs`: only institutions named in the paper's author block; empty if none are legible.
- `limitations`: what the paper itself concedes first; if it concedes nothing, say so plainly.
- `tier`: emerging for new and unproven; strong-followup only for a clear, well-evidenced advance
  on an established line; watchlist for marginal work. Never more.
- `lines`: the research lines below this paper genuinely belongs to, judged by its core bet, not
  its vocabulary. An empty list is fine.
- `summary`: one or two sentences on what it does and why it matters to this atlas.
- `explained`: before (the state of things just before this paper), problem, idea (two or three
  sentences a reader could repeat), method (what is trained, frozen, combined), evidence (what
  results, how strong), limitations, why_it_matters. Plain prose, no bullet lists, no markdown.
- `short`: the paper's own short name for its method, or a two-to-four-word name if it has none.
- Reject (decision "reject", with the reason) if it is out of scope, or too marginal for a
  curated atlas: a narrow application with no transferable idea, or a benchmark tweak.

Research lines:
{line_list}"""


# --------------------------------------------------------------------------- Claude

def _claude(system: str, paper_block: dict, prompt: str, schema: dict) -> dict:
    import anthropic

    client = anthropic.Anthropic()
    resp = client.beta.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": [paper_block, {"type": "text", "text": prompt}]}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined: {getattr(resp.stop_details, 'category', None)}")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("Claude hit max_tokens before finishing the entry")
    text = "".join(b.text for b in resp.content if b.type == "text")
    return json.loads(text)


def _paper_block(meta: dict, src: sources.Source) -> dict:
    header = (f"Title: {meta['title']}\narXiv: {meta['arxiv']}\nAuthors: {', '.join(meta['authors'])}\n"
              f"Source: {src.origin} ({src.depth})\n\n")
    # Cached so the revision call reuses the paper text instead of paying for it twice.
    return {"type": "text", "text": f"<paper>\n{header}{src.text}\n</paper>",
            "cache_control": {"type": "ephemeral"}}


def claude_draft(system, block, schema) -> dict:
    return _claude(system, block, "Write the atlas entry for this paper, or reject it.", schema)


def claude_revise(system, block, schema, draft, review) -> dict:
    prompt = (
        "Your earlier draft was fact-checked by an independent reviewer against the same paper "
        "text. Check each issue against the paper. Where the reviewer is right, fix it; where the "
        "paper supports your original wording, keep it and say why in `reason`. Return the full "
        "corrected entry. If the reviewer showed the paper is out of scope, reject it.\n\n"
        f"<draft>\n{json.dumps(draft, indent=2, ensure_ascii=False)}\n</draft>\n\n"
        f"<review>\n{json.dumps(review['issues'], indent=2, ensure_ascii=False)}\n"
        f"Reviewer notes: {review['notes']}\n</review>"
    )
    return _claude(system, block, prompt, schema)


# --------------------------------------------------------------------------- writing

def _slug(s: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s.lower())).strip("-")[:40] or "paper"


def paper_id(short: str, year: str) -> str:
    base = f"{_slug(short)}-{year}"
    pid, n = base, 2
    while (config.DATA / "papers" / f"{pid}.yaml").exists():
        pid, n = f"{base}-{n}", n + 1
    return pid


def build_entry(meta: dict, draft: dict, src: sources.Source, abstract: str) -> dict:
    year = (meta.get("date") or "")[:4] or str(date.today().year)
    explained = {k: draft["explained"][k].strip() for k in EXPLAINED_FIELDS
                 if draft["explained"].get(k, "").strip()}
    explained["depth"] = src.depth
    return {
        "id": paper_id(draft["short"], year),
        "type": "paper",
        "title": meta["title"],
        "short": draft["short"],
        "arxiv": str(meta["arxiv"]),
        "date": meta.get("date") or "",
        "venue": {"name": "arXiv", "status": "preprint"},
        "orgs": draft["orgs"],
        "authors": meta.get("authors") or [],
        "tier": draft["tier"],
        "sections": sorted(set(draft["sections"]), key=SECTIONS.index) or ["generation"],
        "lines": sorted(set(draft["lines"])),
        "links": {"code": None, "weights": None, "project": None, "pdf": f"https://arxiv.org/pdf/{meta['arxiv']}"},
        "status": {"code": "none", "weights": "none", "verified": True,
                   "verified_on": date.today().isoformat(),
                   "verified_by": f"pipeline ({CLAUDE_MODEL} drafted, {os.environ.get('OPENAI_MODEL') or 'gpt-5'} checked)"},
        "summary": draft["summary"].strip(),
        "explanation": None,
        "explained": explained,
        "abstract": abstract,
    }


def validates() -> tuple[bool, str]:
    r = subprocess.run([sys.executable, "scripts/validate.py"], cwd=config.ROOT,
                       capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr)[-3000:]


# --------------------------------------------------------------------------- main loop

def queue() -> list[tuple[float, object, dict]]:
    items = []
    for f in config.CANDIDATES.glob("*.yaml"):
        doc = yaml.safe_load(f.read_text()) or {}
        rev = doc.get("_review") or {}
        if (rev.get("curation") or {}).get("status") == "held":
            continue
        items.append((float(rev.get("score", 0)), f, doc))
    items.sort(key=lambda t: t[0], reverse=True)
    return items


def curate_one(path, doc, lines, schema, system, dry_run) -> dict:
    meta = {"title": doc["title"], "arxiv": str(doc["arxiv"]), "authors": doc.get("authors") or [],
            "date": str(doc.get("date") or "")}
    log = {"candidate": path.stem, "arxiv": meta["arxiv"], "title": meta["title"],
           "started": datetime.now(timezone.utc).isoformat(), "claude_model": CLAUDE_MODEL,
           "rounds": []}
    src = sources.fetch(meta["arxiv"], doc.get("summary", ""))
    log.update(source=src.origin, depth=src.depth, truncated=src.truncated)
    block = _paper_block(meta, src)

    draft = claude_draft(system, block, schema)
    log["rounds"].append({"step": "claude-draft", "output": draft})
    outcome, reason = "held", "reviewers did not agree within the round limit"

    for rnd in range(1, REVIEW_ROUNDS + 1):
        if draft["decision"] == "reject":
            outcome, reason = "rejected", f"Claude: {draft['reason']}"
            break
        rev = review_gpt.review(block["text"], draft, rnd)
        log["rounds"].append({"step": f"gpt-review-{rnd}", "output": rev})
        if rev["verdict"] == "approve" and rev["in_scope"]:
            outcome, reason = "approved", "approved by both reviewers"
            break
        if rev["verdict"] == "reject" or not rev["in_scope"]:
            outcome, reason = "rejected", f"GPT: {rev['notes']}"
            break
        if rnd < REVIEW_ROUNDS:
            draft = claude_revise(system, block, schema, draft, rev)
            log["rounds"].append({"step": f"claude-revise-{rnd}", "output": draft})
        else:
            reason = f"still disputed after {REVIEW_ROUNDS} reviews: " + "; ".join(
                i["problem"] for i in rev["issues"][:3])

    if outcome == "approved":
        entry = build_entry(meta, draft, src, doc.get("summary", ""))
        target = config.DATA / "papers" / f"{entry['id']}.yaml"
        if dry_run:
            outcome = "published (dry run)"
        else:
            target.write_text(yaml.safe_dump(entry, sort_keys=False, allow_unicode=True, width=100))
            ok, out = validates()
            if ok:
                outcome = "published"
                log["paper_id"] = entry["id"]
                path.unlink()
            else:
                target.unlink()
                outcome, reason = "held", "entry failed validation: " + out[-600:]

    if outcome == "rejected" and not dry_run:
        path.unlink()
    if outcome == "held" and not dry_run:
        doc.setdefault("_review", {})["curation"] = {
            "status": "held", "reason": reason, "on": date.today().isoformat()}
        path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100))

    log.update(outcome=outcome, reason=reason)
    if not dry_run:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        (LOG_DIR / f"{path.stem}.json").write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n")
    return log


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=int(os.environ.get("CURATE_MAX_PER_RUN") or 5))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    missing = [k for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY") if not os.environ.get(k)]
    if missing:
        print(f"Curation skipped: {', '.join(missing)} not set. Candidates stay in the review queue.")
        return 0

    lines = load_lines()
    schema = draft_schema([l["id"] for l in lines])
    system = system_prompt(lines)
    published = []
    for _, path, doc in queue()[: args.max]:
        print(f"\n== {doc['title'][:90]} ({doc['arxiv']})")
        try:
            log = curate_one(path, doc, lines, schema, system, args.dry_run)
        except Exception as e:  # noqa: BLE001 - one bad paper must not stop the run
            # Retry once on a later run (most errors are transient: rate limits, a flaky
            # fetch); after a second failure, hold it so it cannot burn money every run.
            cur = doc.setdefault("_review", {}).setdefault("curation", {})
            cur["errors"] = cur.get("errors", 0) + 1
            cur["last_error"] = f"{type(e).__name__}: {str(e)[:300]}"
            if cur["errors"] >= 2:
                cur.update(status="held", reason="failed twice", on=date.today().isoformat())
            if not args.dry_run:
                path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100))
            print(f"   error ({cur['errors']}): {cur['last_error']}")
            continue
        print(f"   {log['outcome']}: {log['reason'][:200]}  [{log['depth']}]")
        if log["outcome"] == "published":
            published.append(log["paper_id"])

    print(f"\nPublished {len(published)}: {', '.join(published) or 'none'}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as fh:
            fh.write(f"published={len(published)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
