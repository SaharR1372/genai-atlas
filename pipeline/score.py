"""
Stages 2-4: relevance filter, quality score, and duplicate check.

All rule-based. The point is not to decide what belongs in the atlas — a human or a
review session does that — but to turn a few hundred daily preprints into a
short, ranked queue that is actually reviewable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import yaml

from . import config
from .discover import Candidate


def _norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def has_term(term: str, text: str, *, case_sensitive: bool = False) -> bool:
    """Whole-word (or whole-phrase) match, tolerating a plural "s".

    Plain substring matching made "mit" hit "submit", "eth" hit "method", and the
    atlas paper STREAM hit "downstream", which put off-topic papers in the queue.
    """
    flags = 0 if case_sensitive else re.IGNORECASE
    pattern = r"(?<![A-Za-z0-9])" + re.escape(term) + r"s?(?![A-Za-z0-9])"
    return re.search(pattern, text, flags) is not None


def _any_term(terms, text: str) -> list[str]:
    return [t for t in terms if has_term(t, text)]


def _names_atlas_paper(short: str, text: str) -> bool:
    # An all-caps short name (STREAM, REPA) is an acronym: match its case exactly,
    # or ordinary English words collide with it.
    acronym = short.isupper() and len(short) <= 10
    return has_term(short, text, case_sensitive=acronym)


@dataclass
class Assessment:
    candidate: Candidate
    sections: list[str] = field(default_factory=list)
    score: float = 0.0
    reasons: list[str] = field(default_factory=list)
    duplicate_of: str | None = None
    excluded_by: str | None = None

    @property
    def admitted(self) -> bool:
        return (
            self.excluded_by is None
            and self.duplicate_of is None
            and bool(self.sections)
            and self.score >= config.MIN_SCORE
        )


def load_atlas_index() -> dict:
    """Existing ids, arXiv ids, and normalized titles, for the duplicate check."""
    arxiv_ids, titles, shorts = set(), set(), {}
    papers_dir = config.DATA / "papers"
    if papers_dir.exists():
        for f in papers_dir.glob("*.yaml"):
            doc = yaml.safe_load(f.read_text()) or {}
            if doc.get("arxiv"):
                arxiv_ids.add(str(doc["arxiv"]))
            if doc.get("title"):
                titles.add(_norm_title(doc["title"]))
            shorts[f.stem] = doc.get("short") or doc.get("title", "")
    return {"arxiv_ids": arxiv_ids, "titles": titles, "papers": shorts}


def assess(cand: Candidate, atlas: dict) -> Assessment:
    a = Assessment(candidate=cand)
    raw = f"{cand.title} {cand.abstract}"
    haystack = raw.lower()

    # ---- duplicate check (deterministic, runs first: cheapest rejection) ----
    if cand.arxiv in atlas["arxiv_ids"]:
        a.duplicate_of = cand.arxiv
        return a
    if _norm_title(cand.title) in atlas["titles"]:
        a.duplicate_of = "title match"
        return a

    # ---- scope exclusion (images only) ----
    excluded = _any_term(config.EXCLUDE_TERMS, haystack)
    if excluded:
        a.excluded_by = excluded[0]
        return a

    # ---- hard gate: must actually be about generating or editing images ----
    core_hits = _any_term(config.REQUIRED_CORE_TERMS, haystack)
    if not core_hits:
        a.excluded_by = "no core image-generation term"
        return a
    a.reasons.append(f"core topic: {', '.join(core_hits[:3])}")
    # a core term in the TITLE is much stronger evidence than one buried in the abstract
    if _any_term(config.REQUIRED_CORE_TERMS, cand.title):
        a.score += config.SCORE_WEIGHTS["core_in_title"]
        a.reasons.append("core topic appears in the title")

    # ---- relevance: which sections does it touch? ----
    for section, terms in config.SECTION_TERMS.items():
        if _any_term(terms, haystack):
            a.sections.append(section)
    if not a.sections:
        return a
    a.score += config.SCORE_WEIGHTS["section_hit"] * len(a.sections)
    a.reasons.append(f"matches sections: {', '.join(a.sections)}")

    # ---- quality signals ----
    author_blob = " ".join(cand.authors).lower()
    if _any_term(config.STRONG_ORGS, raw) or any(
        has_term(org, raw, case_sensitive=True) for org in config.STRONG_ORGS_CASED
    ):
        a.score += config.SCORE_WEIGHTS["strong_org"]
        a.reasons.append("affiliated with a major lab or university")

    hits = [n for n in config.NOTABLE_AUTHORS if n.lower() in author_blob]
    if hits:
        a.score += config.SCORE_WEIGHTS["notable_author"]
        a.reasons.append(f"notable author: {', '.join(hits)}")

    # does it reference something already in the atlas by name?
    named = [
        short for short in atlas["papers"].values()
        if short and len(short) > 3 and _names_atlas_paper(short, raw)
    ]
    if named:
        a.score += config.SCORE_WEIGHTS["cites_atlas_paper"]
        a.reasons.append(f"mentions atlas work: {', '.join(sorted(set(named))[:4])}")

    if "github.com" in haystack or "code is available" in haystack or "we release" in haystack:
        a.score += config.SCORE_WEIGHTS["has_code"]
        a.reasons.append("code or weights released")

    # Peer review is the one quality signal arXiv metadata carries: the authors' own comment.
    from .curate import entry_venue  # lazy: curate is heavier, and score must stay importable alone
    venue = entry_venue(getattr(cand, "comment", "") or "")
    if venue["status"] != "preprint":
        a.score += config.SCORE_WEIGHTS["accepted_venue"]
        a.reasons.append(f"accepted at {venue['name']} {venue['year']}")

    title_l = cand.title.lower()
    if any(sig in title_l for sig in config.TITLE_SIGNALS):
        a.score += config.SCORE_WEIGHTS["title_signal"]
        a.reasons.append("title suggests a substantive contribution")

    # community signal, when we have it
    if cand.hf_upvotes:
        bump = min(cand.hf_upvotes / 10.0, 5.0)
        a.score += bump
        a.reasons.append(f"{cand.hf_upvotes} upvotes on Hugging Face daily papers")

    return a


def assess_all(cands: list[Candidate]) -> list[Assessment]:
    atlas = load_atlas_index()
    out = [assess(c, atlas) for c in cands]
    out.sort(key=lambda a: a.score, reverse=True)
    return out
