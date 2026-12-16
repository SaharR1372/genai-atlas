"""
Discovery step of the living update. scripts/living_update.sh calls it when about three days
(MIN_HOURS, default 70) have passed since the last discovery.

    python -m pipeline.run                 # discover, score, write candidate queue
                                           # (window = time since the last run, min 4 days)
    python -m pipeline.run --days 14       # force a specific window
    python -m pipeline.run --dry-run       # report only, write nothing
    python -m pipeline.run --top 40        # how many admitted candidates to keep

This step decides nothing about publication (D006): it only produces
`data/monitor/candidates/*.yaml` plus a run report. Publishing is pipeline/curate.py's job,
which takes the top queued candidate each day (CURATE_MAX_PER_DAY, default 1) through the review
chain (Claude drafts, three Claude judges, GPT or the Claude fallback fact-checks, Claude approves)
and writes approved entries to data/papers/ itself.
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timezone

import yaml

from . import config
from .discover import Candidate, discover
from .score import assess, assess_all, load_atlas_index


def _slug(title: str, arxiv: str) -> str:
    import re
    words = re.sub(r"[^a-z0-9 ]+", "", title.lower()).split()[:4]
    stem = "-".join(words) or "candidate"
    return f"{stem}-{arxiv.replace('.', '')}"


def write_candidate(a) -> str:
    c = a.candidate
    doc = {
        "id": _slug(c.title, c.arxiv),
        "type": "paper",
        "title": c.title,
        "arxiv": c.arxiv,
        "date": (c.published or "")[:7],
        "venue": {"name": "arXiv", "status": "preprint"},
        "orgs": [],
        "authors": c.authors[:8],
        "tier": "emerging",          # automation never proposes higher than this (D006)
        "sections": a.sections,
        "links": {"code": None, "weights": None, "project": None, "pdf": None},
        "status": {"code": "none", "weights": "none", "verified": False,
                   "verified_on": None, "verified_by": None},
        "summary": c.abstract[:700],
        "explanation": None,
        # review metadata, stripped when promoted into data/papers/
        "_review": {
            "score": round(a.score, 1),
            "reasons": a.reasons,
            "source": c.source,
            "hf_upvotes": c.hf_upvotes,
            "discovered_on": date.today().isoformat(),
        },
    }
    path = config.CANDIDATES / f"{doc['id']}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100))
    return doc["id"]


def load_state() -> dict:
    if config.STATE_FILE.exists():
        return json.loads(config.STATE_FILE.read_text())
    return {}


def lookback_days(state: dict, now: datetime) -> int:
    """Cover everything since the last recorded run, never less than the normal window.

    A fixed 4-day window silently lost three months when the workflow failed from
    September to December 2026: once runs resumed, they only looked back four days.
    """
    last = state.get("last_run")
    if not last:
        return config.LOOKBACK_DAYS
    try:
        gap = (now - datetime.fromisoformat(last)).days + 1
    except ValueError:
        return config.LOOKBACK_DAYS
    return max(config.LOOKBACK_DAYS, min(gap, config.MAX_LOOKBACK_DAYS))


def queue_size(days: int) -> int:
    return max(config.QUEUE_MIN, min(round(days * config.QUEUE_PER_DAY), config.QUEUE_MAX))


def already_proposed(state: dict) -> set[str]:
    """Candidate ids from earlier runs, plus any still sitting in the queue.

    A reviewer rejects a candidate by deleting its file; remembering it in state.json
    keeps the next wide sweep from proposing it again.
    """
    seen = {cid for run in state.get("runs", []) for cid in run.get("admitted", [])}
    if config.CANDIDATES.exists():
        seen |= {f.stem for f in config.CANDIDATES.glob("*.yaml")}
    return seen


def prune_queue(dry_run: bool = False) -> list[str]:
    """Drop queued candidates that the current filter would no longer admit.

    Only machine-written files (those still carrying `_review`) are touched, so a
    candidate a reviewer has started editing is left alone. Runs when the filter is
    tightened, so the open queue does not keep papers the new rules reject.
    """
    if not config.CANDIDATES.exists():
        return []
    atlas = load_atlas_index()
    dropped = []
    for f in sorted(config.CANDIDATES.glob("*.yaml")):
        doc = yaml.safe_load(f.read_text()) or {}
        review = doc.get("_review")
        if not review:
            continue
        c = Candidate(
            arxiv=str(doc.get("arxiv", "")), title=doc.get("title", ""),
            abstract=doc.get("summary", ""), authors=doc.get("authors") or [],
            published=str(doc.get("date", "")), hf_upvotes=review.get("hf_upvotes"),
        )
        a = assess(c, atlas)
        # The stored summary is the abstract cut at 700 characters, so a missing core
        # term may just have been truncated away. Drop only on positive evidence.
        if a.duplicate_of or a.excluded_by in config.EXCLUDE_TERMS:
            why = "now in the atlas" if a.duplicate_of else f"excluded by '{a.excluded_by}'"
            dropped.append(f"{f.stem} ({why})")
            if not dry_run:
                f.unlink()
    return dropped


def cap_queue(cap: int = config.QUEUE_CAP, dry_run: bool = False) -> list[str]:
    """Keep the `cap` best-scoring unheld candidates; drop the rest (logged by caller)."""
    if not config.CANDIDATES.exists():
        return []
    open_items = []
    for f in config.CANDIDATES.glob("*.yaml"):
        rev = (yaml.safe_load(f.read_text()) or {}).get("_review") or {}
        if (rev.get("curation") or {}).get("status") == "held":
            continue
        open_items.append((float(rev.get("score", 0)), f))
    open_items.sort(key=lambda t: t[0], reverse=True)
    dropped = [f for _, f in open_items[cap:]]
    if not dry_run:
        for f in dropped:
            f.unlink()
    return [f.stem for f in dropped]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=None,
                    help="window to sweep; default: since the last run (min 4 days)")
    ap.add_argument("--top", type=int, default=None,
                    help="admitted candidates to keep; default scales with the window")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    started = datetime.now(timezone.utc)
    state = load_state()
    if args.days is None:
        args.days = lookback_days(state, started)
    if args.top is None:
        args.top = queue_size(args.days)
    seen = already_proposed(state)

    dropped = prune_queue(args.dry_run)
    if dropped:
        print(f"Dropped {len(dropped)} queued candidates the current filter rejects:")
        for d in dropped:
            print(f"  - {d}")
    print(f"Discovering papers from the last {args.days} days...")
    cands = discover(args.days)
    print(f"  {len(cands)} raw candidates")

    assessments = assess_all(cands)
    fresh = [a for a in assessments if a.admitted
             and _slug(a.candidate.title, a.candidate.arxiv) not in seen]
    repeats = sum(1 for a in assessments if a.admitted) - len(fresh)
    admitted = fresh[: args.top]
    dupes = [a for a in assessments if a.duplicate_of]
    off_topic = [a for a in assessments if a.excluded_by == "no core image-generation term"]
    excluded = [a for a in assessments if a.excluded_by and a.excluded_by != "no core image-generation term"]
    irrelevant = [a for a in assessments if not a.sections and not a.excluded_by and not a.duplicate_of]

    print(f"  {len(dupes)} already in the atlas")
    print(f"  {len(off_topic)} not about image generation or editing")
    print(f"  {len(excluded)} out of scope (video/3D/audio, perception, LLM/agent work)")
    print(f"  {len(irrelevant)} matched no section")
    print(f"  {repeats} already proposed by an earlier run")
    print(f"  {len(admitted)} admitted to the review queue\n")

    for a in admitted:
        print(f"  [{a.score:5.1f}] {a.candidate.arxiv}  {a.candidate.title[:78]}")
        for r in a.reasons:
            print(f"          · {r}")

    if args.dry_run:
        print("\n(dry run: no candidate files written)")
        return 0

    written = [write_candidate(a) for a in admitted]
    trimmed = cap_queue()
    if trimmed:
        print(f"Queue over {config.QUEUE_CAP}: dropped {len(trimmed)} lowest-scoring candidates")

    config.STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["last_run"] = started.isoformat()
    state["last_run_stats"] = {
        "raw": len(cands), "admitted": len(admitted), "duplicates": len(dupes),
        "off_topic": len(off_topic), "out_of_scope": len(excluded),
        "irrelevant": len(irrelevant), "repeats": repeats, "days": args.days,
        "trimmed": len(trimmed),
    }
    state.setdefault("runs", []).append(
        {"at": started.isoformat(), "admitted": written}
    )
    state["runs"] = state["runs"][-60:]
    config.STATE_FILE.write_text(json.dumps(state, indent=2) + "\n")

    print(f"\nWrote {len(written)} candidates to {config.CANDIDATES.relative_to(config.ROOT)}/")
    print("Review them, then promote with scripts/verify_paper.py. Nothing is added automatically.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
