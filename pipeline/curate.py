"""
Automatic curation: turn queued candidates into verified atlas entries, with two models
checking each other.

For each candidate, highest score first:
  1. fetch the full text (pipeline.sources)
  2. Claude drafts the entry from that text, or rejects the paper as out of scope
  2b. Claude's three initial judges check the draft independently (pipeline/judges.py):
     correctness of concepts and claims, clarity of the writing, and placement among the atlas's
     lines; if any finds a problem, Claude revises once from their pooled findings
  3. GPT fact-checks the draft against the same text and writes its issues and notes
                                                                (review round 1)
  4. if GPT raised anything, Claude fixes what is right and keeps what the paper supports,
     or rejects; GPT then checks the revision and writes any notes  (review round 2)
  5. Claude's final approval: Claude reads GPT's last review and approves, holds, or
     rejects the exact text GPT approved (it cannot change it here, so nothing unreviewed
     is published)
  6. the entry is published only if GPT approved, Claude approved, and
     scripts/validate.py still passes with it in place

Outcomes: `published` (written to data/papers/, candidate deleted), `rejected` (candidate
deleted, reason logged), `held` (still disputed after the last round; left in the queue,
marked, and not retried automatically). Every round is logged to
data/monitor/curation/<candidate>.json so any entry can be audited later.

    python -m pipeline.curate                # up to the daily budget (CURATE_MAX_PER_DAY, default 1)
    python -m pipeline.curate --max 2        # fewer, e.g. to test
    python -m pipeline.curate --dry-run      # run the models, write nothing
    python -m pipeline.curate --requeue welm-image-2026   # re-curate a published paper
    python -m pipeline.curate --only <candidate>          # just these (held ones included)

A re-curated paper keeps its id. Its published entry is replaced only if the new entry is
approved by everyone and validates; otherwise the old entry stays exactly as it was.

The daily budget counts every candidate attempted (published, rejected, held, or failed) in
data/monitor/curation/budget.json, so a manual run on the same day cannot exceed it.

Uses the `claude` and `codex` command-line tools signed in with the maintainer's subscriptions
(no API keys, no per-token fees). Without `claude` it exits cleanly and does nothing; when GPT is
unavailable (usage limit, not installed, signed out) the review runs on Claude Opus.
Automation never assigns `landmark` or `core` and never edits a line's arc: those stay
with review sessions.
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

from . import config, judges, review_gpt, sources, textclean
from .llm_cli import UsageLimit

# Models: Sonnet drafts and revises; the judges run one tier cheaper (judges.JUDGE_MODEL,
# Haiku) from checklists written by Opus; Opus gives the final approval.
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL") or "sonnet"
FINAL_MODEL = os.environ.get("CLAUDE_FINAL_MODEL") or "opus"
FALLBACK_LABEL = os.environ.get("REVIEW_FALLBACK_MODEL") or "opus"  # the reviewer when GPT is down
REVIEW_ROUNDS = 2
MAX_PER_DAY = int(os.environ.get("CURATE_MAX_PER_DAY") or 1)
FINAL_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["decision", "reason"],
    "properties": {
        "decision": {"type": "string", "enum": ["approve", "hold", "reject"]},
        "reason": {"type": "string"},
    },
}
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
- `tier`: emerging for new and unproven (only for a paper under 12 months old); strong-followup only for a clear, well-evidenced advance
  on an established line; watchlist for marginal work. Never more.
- `lines`: the research lines below this paper genuinely belongs to, judged by its core bet, not
  its vocabulary. An empty list is fine.
- `summary`: two to four sentences, 30 to 80 words, that stand alone: what it does, how, and the
  main result with its comparison. Expand abbreviations a newcomer would not know.
- `explained`: before (the state of things just before this paper), problem, idea (two or three
  sentences a reader could repeat), method (what is trained, frozen, combined), evidence (what
  results, how strong), limitations, why_it_matters. Plain prose, no bullet lists, no markdown.
  Start `idea` with the idea itself and `evidence` with the main result; keep `evidence` under
  220 words.
- Write for visitors of a public site: an engineer who is new to this subfield and may not be a
  native English speaker. Short sentences, common words, no dashes as punctuation.
- Never mention the atlas, this entry, the provided or fetched text, or how the entry was made. A
  judgement that is yours and not the paper's begins with "Our reading:"; `why_it_matters` is
  always our view and needs no label.
- `short`: the paper's own short name for its method, or a two-to-four-word name if it has none.
- Reject (decision "reject", with the reason) if it is out of scope, or too marginal for a
  curated atlas: a narrow application with no transferable idea, or a benchmark tweak.

Research lines:
{line_list}"""


# --------------------------------------------------------------------------- Claude

def _claude(system: str, paper_block: dict, prompt: str, schema: dict, model: str | None = None) -> dict:
    from .llm_cli import claude_json
    return claude_json(system, paper_block["text"], prompt + " The paper text is on stdin.", schema,
                       model=model or CLAUDE_MODEL)


FOUNDATIONAL_NOTE = (
    "Editor's note: the atlas editor selected this paper as a foundational precursor for the atlas's "
    "teaching path. Its date (before 2023) is expected and is not a reason to reject it; judge scope "
    "by topic only. Every other rule applies unchanged, and the entry must still come from this text.\n\n")


def _paper_block(meta: dict, src: sources.Source) -> dict:
    header = (f"Title: {meta['title']}\narXiv: {meta['arxiv']}\nAuthors: {', '.join(meta['authors'])}\n"
              f"Source: {src.origin} ({src.depth})\n\n")
    if meta.get("foundational"):
        header = FOUNDATIONAL_NOTE + header
    return {"type": "text", "text": f"<paper>\n{header}{src.text}\n</paper>"}


def claude_draft(system, block, schema, held_reason: str | None = None) -> dict:
    prompt = "Write the atlas entry for this paper, or reject it."
    if held_reason:
        prompt += ("\n\nAn earlier review chain held this paper's entry for this reason; make sure "
                   f"the new entry does not repeat the problem:\n<held_reason>\n{held_reason}\n</held_reason>")
    return _claude(system, block, prompt, schema)


def claude_revise(system, block, schema, draft, review,
                  by="an independent reviewer against the same paper text") -> dict:
    prompt = (
        f"Your earlier draft was checked by {by}. Check each issue against the paper. Where the reviewer is right, fix it; where the "
        "paper supports your original wording, keep it and say why in `reason`. Return the full "
        "corrected entry. If the reviewer showed the paper is out of scope, reject it.\n\n"
        f"<draft>\n{json.dumps(draft, indent=2, ensure_ascii=False)}\n</draft>\n\n"
        f"<review>\n{json.dumps(review['issues'], indent=2, ensure_ascii=False)}\n"
        f"Reviewer notes: {review['notes']}\n</review>"
    )
    return _claude(system, block, prompt, schema)


def claude_final(system, block, draft, review) -> dict:
    prompt = (
        "Final approval. The independent reviewer has approved the entry below after checking it "
        "against the same paper text, and left the notes shown. You cannot edit the entry now. "
        "`approve` only if every claim is supported by the paper and none of the reviewer's notes "
        "points to a real error or overstatement. `hold` if something should be fixed before it "
        "is published (a person will look at it); say exactly what in `reason`. `reject` if the "
        "paper does not belong in the atlas.\n\n"
        "The entry's own `decision` and `reason` working fields are left out; judge only the "
        "entry content.\n\n"
        f"<draft>\n{json.dumps(judges._entry_only(draft), indent=2, ensure_ascii=False)}\n</draft>\n\n"
        f"<review>\n{json.dumps(review['issues'], indent=2, ensure_ascii=False)}\n"
        f"Reviewer notes: {review['notes']}\n</review>"
    )
    return _claude(system, block, prompt, FINAL_SCHEMA, model=FINAL_MODEL)


# --------------------------------------------------------------------------- daily budget

def _budget_path():
    return LOG_DIR / "budget.json"


def attempted_today() -> int:
    try:
        b = json.loads(_budget_path().read_text())
    except (OSError, ValueError):
        return 0
    return int(b.get("attempted", 0)) if b.get("date") == date.today().isoformat() else 0


def record_attempt(delta: int = 1) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    _budget_path().write_text(json.dumps(
        {"date": date.today().isoformat(), "attempted": max(0, attempted_today() + delta)}) + "\n")


# --------------------------------------------------------------------------- writing

def _slug(s: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s.lower())).strip("-")[:40] or "paper"


def paper_id(short: str, year: str) -> str:
    base = f"{_slug(short)}-{year}"
    pid, n = base, 2
    while (config.DATA / "papers" / f"{pid}.yaml").exists():
        pid, n = f"{base}-{n}", n + 1
    return pid


def entry_tier(tier: str, paper_date: str, today: date | None = None) -> str:
    """The tier rules reserve `emerging` for papers under 12 months old; an older paper the drafter calls
    emerging becomes strong-followup. Only an Opus review raises a tier further."""
    today = today or date.today()
    try:
        y, m = (int(x) for x in str(paper_date)[:7].split("-"))
    except ValueError:
        return tier
    months = (today.year - y) * 12 + today.month - m
    return "strong-followup" if tier == "emerging" and months > 12 else tier


_VENUE = re.compile(
    r"\b(NeurIPS|NIPS|ICLR|ICML|CVPR|ICCV|ECCV|AAAI|IJCAI|WACV|MICCAI|TPAMI|TMLR|IJCV|SIGGRAPH Asia|SIGGRAPH)"
    r"[\s'’]*(20\d\d)", re.I)
_JOURNALS = {"TPAMI", "TMLR", "IJCV"}


def entry_venue(comment: str) -> dict:
    """The venue from the authors' arXiv comment ("Accepted at ICLR 2025"), else an arXiv preprint.
    A workshop mention is never read as the main conference."""
    m = _VENUE.search(comment or "")
    if not m or re.search(r"workshop", comment, re.I):
        return {"name": "arXiv", "status": "preprint"}
    name = next(v for v in ["NeurIPS", "NIPS", "ICLR", "ICML", "CVPR", "ICCV", "ECCV", "AAAI", "IJCAI", "WACV",
                            "MICCAI", "TPAMI", "TMLR", "IJCV", "SIGGRAPH Asia", "SIGGRAPH"]
                if v.lower() == m.group(1).lower())
    name = "NeurIPS" if name == "NIPS" else name
    return {"name": name, "year": int(m.group(2)), "status": "journal" if name in _JOURNALS else "conference"}


def reviewer_label(models: list[str]) -> str:
    """Name the model that actually fact-checked the draft: GPT through Codex, or the Claude
    fallback when GPT was unavailable. Mixed rounds name both."""
    gpt = [m for m in models if not m.startswith("claude")]
    fallback = [m for m in models if m.startswith("claude")]
    if fallback and not gpt:
        return f"Claude {FALLBACK_LABEL} checked (GPT unavailable)"
    if fallback:
        return f"GPT {os.environ.get('OPENAI_MODEL') or 'via Codex'} and Claude {FALLBACK_LABEL} checked"
    return f"GPT {os.environ.get('OPENAI_MODEL') or 'via Codex'} checked"


def build_entry(meta: dict, draft: dict, src: sources.Source, abstract: str,
                reviewers: list[str] | None = None) -> dict:
    year = (meta.get("date") or "")[:4] or str(date.today().year)
    explained = {k: draft["explained"][k].strip() for k in EXPLAINED_FIELDS
                 if draft["explained"].get(k, "").strip()}
    explained["depth"] = src.depth
    return {
        "id": paper_id(draft["short"], year),
        "type": "paper",
        "title": textclean.clean(meta["title"]),
        "short": draft["short"],
        "arxiv": str(meta["arxiv"]),
        "date": meta.get("date") or "",
        "venue": entry_venue(meta.get("comment") or ""),
        "orgs": draft["orgs"],
        "authors": meta.get("authors") or [],
        "tier": entry_tier(draft["tier"], meta.get("date") or ""),
        "sections": sorted(set(draft["sections"]), key=SECTIONS.index) or ["generation"],
        "lines": sorted(set(draft["lines"])),
        "links": {"code": textclean.code_link(abstract), "weights": None, "project": None, "pdf": f"https://arxiv.org/pdf/{meta['arxiv']}"},
        "status": {"code": "released" if textclean.code_link(abstract) else "none", "weights": "none", "verified": True,
                   "verified_on": date.today().isoformat(),
                   "added_on": date.today().isoformat(),
                   "verified_by": f"pipeline (Claude {CLAUDE_MODEL} drafted, {reviewer_label(reviewers or [])})"},
        "summary": draft["summary"].strip(),
        "explanation": None,
        "explained": explained,
        "abstract": textclean.clean(abstract),
    }


def validates() -> tuple[bool, str]:
    r = subprocess.run([sys.executable, "scripts/validate.py"], cwd=config.ROOT,
                       capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr)[-3000:]


# --------------------------------------------------------------------------- main loop

def requeue(paper: str) -> str:
    """Put a published paper back in the queue to be curated again; returns the candidate stem."""
    d = yaml.safe_load((config.DATA / "papers" / f"{paper}.yaml").read_text())
    stem = f"recurate-{paper}"
    # Same shape as a discovered candidate (it must pass the paper schema), unverified, with
    # the abstract as `summary` and the old explanation removed: the models start from the paper.
    cand = {k: v for k, v in d.items() if k not in ("explained", "explanation", "abstract")}
    cand.update(id=stem, summary=d.get("abstract") or d.get("summary") or "",
                status={**(d.get("status") or {}), "verified": False, "verified_on": None,
                        "verified_by": None},
                _review={"score": 0, "replaces": paper})
    config.CANDIDATES.mkdir(parents=True, exist_ok=True)
    (config.CANDIDATES / f"{stem}.yaml").write_text(
        yaml.safe_dump(cand, sort_keys=False, allow_unicode=True, width=100))
    return stem


def known_arxiv() -> set[str]:
    """arXiv ids already in the atlas, published or archived."""
    ids = set()
    for d in (config.DATA / "papers", config.DATA / "archive" / "papers"):
        for f in d.glob("*.yaml"):
            a = (yaml.safe_load(f.read_text()) or {}).get("arxiv")
            if a:
                ids.add(str(a))
    return ids


HELD_RETRY_DAYS = 3


def retry_due(cur: dict, today: date | None = None) -> bool:
    """A held paper gets one automatic second run, a few days later, with the hold reason
    given to the drafter. Papers that failed twice, or were already retried, stay held."""
    if cur.get("retried") or cur.get("reason") == "failed twice" or not cur.get("on"):
        return False
    held_on = date.fromisoformat(str(cur["on"]))
    return ((today or date.today()) - held_on).days >= HELD_RETRY_DAYS


def queue(include_held: bool = False) -> list[tuple[float, object, dict]]:
    items = []
    known = known_arxiv()
    for f in config.CANDIDATES.glob("*.yaml"):
        doc = yaml.safe_load(f.read_text()) or {}
        rev = doc.get("_review") or {}
        if str(doc.get("arxiv")) in known and not rev.get("replaces"):
            # already published: a stale copy of the queue brought it back (2026-12-12)
            f.unlink()
            continue
        if (rev.get("curation") or {}).get("status") == "held" and not include_held \
                and not retry_due(rev["curation"]):
            continue
        items.append((float(rev.get("score", 0)), f, doc))
    items.sort(key=lambda t: t[0], reverse=True)
    return items


def complete_record(doc: dict) -> dict:
    """Queue files written before 2026-12-23 hold at most 700 characters of the abstract and 8
    authors; fetch the full arXiv record for those. On any failure the stored text is used."""
    if len(doc.get("summary") or "") == 700 or len(doc.get("authors") or []) == 8:
        try:
            from .add import fetch_meta
            c = fetch_meta(str(doc["arxiv"]))
            return {**doc, "summary": c.abstract or doc.get("summary", ""), "authors": c.authors or doc.get("authors")}
        except (Exception, SystemExit):  # noqa: BLE001 - never block curation on this
            pass
    return doc


def curate_one(path, doc, lines, schema, system, dry_run) -> dict:
    doc = complete_record(doc)
    meta = {"title": doc["title"], "arxiv": str(doc["arxiv"]), "authors": doc.get("authors") or [],
            "date": str(doc.get("date") or ""),
            "foundational": bool((doc.get("_review") or {}).get("foundational"))}
    log = {"candidate": path.stem, "arxiv": meta["arxiv"], "title": meta["title"],
           "started": datetime.now(timezone.utc).isoformat(), "claude_model": CLAUDE_MODEL,
           "judge_model": judges.JUDGE_MODEL, "final_model": FINAL_MODEL,
           "rounds": []}
    src = sources.fetch(meta["arxiv"], doc.get("summary", ""))
    log.update(source=src.origin, depth=src.depth, truncated=src.truncated)
    block = _paper_block(meta, src)

    prev = (doc.get("_review") or {}).get("curation") or {}
    retrying = prev.get("status") == "held"
    if retrying:
        log["retry_of_hold"] = prev.get("reason", "")
    draft = (claude_draft(system, block, schema, held_reason=prev.get("reason", ""))
             if retrying else claude_draft(system, block, schema))
    log["rounds"].append({"step": "claude-draft", "output": draft})
    outcome, reason = "held", "reviewers did not agree within the round limit"

    if draft["decision"] == "include":
        verdicts = judges.run_all(draft, block["text"], doc.get("summary", ""), lines)
        for name, v in verdicts.items():
            log["rounds"].append({"step": f"judge-{name}", "output": v})
        if any(v["verdict"] != "pass" for v in verdicts.values()):
            draft = claude_revise(system, block, schema, draft, judges.as_review(verdicts),
                                  by="three independent judges (correctness, clarity, placement)")
            log["rounds"].append({"step": "claude-revise-judges", "output": draft})

    rev = None
    for rnd in range(1, REVIEW_ROUNDS + 1):
        if draft["decision"] == "reject":
            outcome, reason = "rejected", f"Claude: {draft['reason']}"
            break
        rev = review_gpt.review(block["text"], draft, rnd, rev)
        log["rounds"].append({"step": f"gpt-review-{rnd}", "output": rev})
        if rev["verdict"] == "approve" and rev["in_scope"]:
            final = claude_final(system, block, draft, rev)
            log["rounds"].append({"step": "claude-final", "output": final})
            if final["decision"] == "approve":
                who = "GPT" if not str(rev.get("model", "")).startswith("claude") else f"Claude {FALLBACK_LABEL} (GPT unavailable)"
                outcome, reason = "approved", f"approved by {who}, then by Claude at final approval"
            elif final["decision"] == "reject":
                outcome, reason = "rejected", f"Claude final: {final['reason']}"
            else:
                outcome, reason = "held", f"Claude final: {final['reason']}"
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

    replaces = (doc.get("_review") or {}).get("replaces")
    if replaces:
        log["replaces"] = replaces
    if outcome == "approved":
        reviewers = [r["output"].get("model", "") for r in log["rounds"]
                     if r["step"].startswith("gpt-review") and isinstance(r.get("output"), dict)]
        log["reviewer"] = reviewer_label(reviewers)
        entry = build_entry(meta, draft, src, doc.get("summary", ""), reviewers)
        if replaces:
            entry["id"] = replaces
        target = config.DATA / "papers" / f"{entry['id']}.yaml"
        previous = target.read_text() if target.exists() else None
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
                if previous is not None:
                    target.write_text(previous)
                else:
                    target.unlink()
                outcome, reason = "held", "entry failed validation: " + out[-600:]

    if outcome == "rejected" and not dry_run:
        path.unlink()
    if outcome == "held" and not dry_run:
        doc.setdefault("_review", {})["curation"] = {
            "status": "held", "reason": reason, "on": date.today().isoformat(),
            "retried": retrying}
        path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100))

    log.update(outcome=outcome, reason=reason)
    if not dry_run:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        (LOG_DIR / f"{path.stem}.json").write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n")
    return log


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=MAX_PER_DAY,
                    help="per-run cap; the daily budget still applies")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--requeue", action="append", default=[], metavar="PAPER_ID",
                    help="re-curate a published paper; its entry is replaced only if approved")
    ap.add_argument("--only", action="append", default=[], metavar="CANDIDATE",
                    help="curate only these candidates (file stems), held ones included")
    args = ap.parse_args()

    from .llm_cli import available
    missing = available()
    if missing:
        print(f"Curation skipped: {', '.join(missing)} not installed. Candidates stay in the queue.")
        return 0

    lines = load_lines()
    schema = draft_schema([l["id"] for l in lines])
    system = system_prompt(lines)
    only = list(args.only)
    for pid in args.requeue:
        only.append(requeue(pid))
    items = queue(include_held=bool(only))
    if only:
        items = [t for t in items if t[1].stem in only]
        missing = set(only) - {t[1].stem for t in items}
        if missing:
            print(f"Not in the queue: {', '.join(sorted(missing))}")
    published = []
    room = max(0, MAX_PER_DAY - attempted_today())
    n = min(args.max, room)
    print(f"Daily budget: {MAX_PER_DAY} papers; {MAX_PER_DAY - room} used today; curating {n} now.")
    for _, path, doc in items[:n]:
        print(f"\n== {doc['title'][:90]} ({doc['arxiv']})")
        if not args.dry_run:
            record_attempt()
        try:
            log = curate_one(path, doc, lines, schema, system, args.dry_run)
        except UsageLimit as e:
            # The plan's limit, not the paper: give the attempt back, leave the candidate
            # untouched, and stop; the next run retries it.
            if not args.dry_run:
                record_attempt(-1)
            print(f"   stopped: usage limit reached; this paper and the rest wait for the next run.\n"
                  f"   {str(e)[:200]}")
            break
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
