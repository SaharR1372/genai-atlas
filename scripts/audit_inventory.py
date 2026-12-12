#!/usr/bin/env python3
"""
Audit phase 1: venue, year and citation metadata for every paper, from Semantic Scholar.

One batch request (arXiv ids, or DOIs where a paper has no arXiv id); nothing personal is sent.
Writes docs/audit/inventory.csv and docs/audit/s2-raw.json, and prints a summary of venue
disagreements and selection-rule flags. Re-running refreshes the files.

    python3 scripts/audit_inventory.py
    python3 scripts/audit_inventory.py --apply-venues   # also correct venues recorded as arXiv

--apply-venues only touches papers recorded as `arXiv` whose Semantic Scholar venue is one of
VENUE_MAP; it rewrites just the venue block of the YAML file and leaves everything else.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from datetime import date
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit"
API = "https://api.semanticscholar.org/graph/v1/paper/batch"
FIELDS = "title,venue,publicationVenue,year,citationCount,influentialCitationCount,publicationTypes,journal,externalIds"

# The owner's "strong venue" list (PLAN.md, selection rule); matched case-insensitively as substrings.
STRONG = ["neurips", "neural information processing", "icml", "international conference on machine learning",
          "iclr", "learning representations", "cvpr", "computer vision and pattern recognition", "iccv",
          "international conference on computer vision", "eccv", "european conference on computer vision",
          "pattern analysis and machine intelligence", "tmlr", "transactions on machine learning research",
          "jmlr", "nature", "science", "siggraph", "transactions on graphics",
          "miccai", "medical image computing", "transactions on medical imaging", "medical image analysis"]


VENUE_MAP = [  # (substring of the S2 venue, short name, status); first match wins
    ("workshops", None, None),  # workshop versions are left for a person to judge
    ("neural information processing", "NeurIPS", "conference"),
    ("learning representations", "ICLR", "conference"),
    ("computer vision and pattern recognition", "CVPR", "conference"),
    ("international conference on computer vision", "ICCV", "conference"),
    ("european conference on computer vision", "ECCV", "conference"),
    ("international conference on machine learning", "ICML", "conference"),
    ("trans. mach. learn. res", "TMLR", "journal"),
    ("journal of machine learning research", "JMLR", "journal"),
    ("pattern analysis and machine intelligence", "IEEE TPAMI", "journal"),
    ("transactions on medical imaging", "IEEE TMI", "journal"),
    ("medical image anal", "Medical Image Analysis", "journal"),
    ("aaai", "AAAI", "conference"),
    ("conference on robot learning", "CoRL", "conference"),
    ("winter conference on applications of computer vision", "WACV", "conference"),
    ("empirical methods in natural language processing", "EMNLP", "conference"),
]


def mapped(v: str):
    v = (v or "").lower()
    for sub, name, status in VENUE_MAP:
        if sub in v:
            return name, status
    return None, None


def apply_venues(rows) -> list[str]:
    import re
    changed = []
    for r in rows:
        if r["recorded_venue"] != "arXiv":
            continue
        name, status = mapped(r["s2_venue"])
        if not name:
            continue
        f = ROOT / "data" / "papers" / f"{r['id']}.yaml"
        text = f.read_text()
        new, n = re.subn(r"(?m)^venue:\n  name: arXiv\n  status: preprint\n",
                         f"venue:\n  name: {name}\n  status: {status}\n", text)
        if n == 1:
            f.write_text(new)
            changed.append(f"{r['id']}: arXiv -> {name}")
    return changed


def strong(v: str) -> bool:
    v = (v or "").lower()
    return any(s in v for s in STRONG)


def main() -> int:
    papers = [yaml.safe_load(f.read_text()) for f in sorted((ROOT / "data" / "papers").glob("*.yaml"))]
    ids = [f"ARXIV:{p['arxiv']}" if p.get("arxiv") else f"DOI:{p.get('doi')}" for p in papers]
    cache = OUT / "s2-raw.json"
    if cache.exists() and "--refresh" not in sys.argv:  # S2 rate-limits; reuse the last fetch
        saved = json.loads(cache.read_text())
        if all(p["id"] in saved for p in papers):
            return report(papers, [saved[p["id"]] for p in papers])
    for attempt in range(5):
        r = requests.post(API, params={"fields": FIELDS}, json={"ids": ids}, timeout=120)
        if r.status_code == 200:
            break
        time.sleep(10 * (attempt + 1))
    else:
        print(f"Semantic Scholar failed: {r.status_code} {r.text[:300]}")
        return 1
    raw = r.json()
    OUT.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(dict(zip([p["id"] for p in papers], raw)), indent=1))
    return report(papers, raw)


def report(papers, raw) -> int:

    this_year = date.today().year
    rows = []
    for p, s in zip(papers, raw):
        s = s or {}
        venue = s.get("venue") or ((s.get("publicationVenue") or {}).get("name")) or ""
        year = s.get("year") or ""
        cites = s.get("citationCount")
        age = max(1, this_year - int(year)) if year else 1
        rec_venue = (p.get("venue") or {}).get("name", "")
        rows.append({
            "id": p["id"], "tier": p.get("tier"), "section": (p.get("sections") or [""])[0],
            "date": p.get("date"), "recorded_venue": rec_venue, "s2_venue": venue, "s2_year": year,
            "citations": cites if cites is not None else "", "cites_per_year": round(cites / age) if cites else "",
            "strong_venue": strong(venue) or strong(rec_venue),
            "venue_mismatch": bool(venue) and venue.lower() not in rec_venue.lower() and rec_venue.lower() not in venue.lower(),
            "found": bool(s), "title": p.get("title", "")[:90],
        })
    with open(OUT / "inventory.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} papers; not found on S2: {sum(not r['found'] for r in rows)}; "
          f"venue mismatches: {sum(r['venue_mismatch'] for r in rows)}; strong venue: {sum(r['strong_venue'] for r in rows)}")
    if "--apply-venues" in sys.argv:
        changed = apply_venues(rows)
        (OUT / "venue-corrections.txt").write_text("\n".join(changed) + "\n")
        print(f"corrected {len(changed)} venues (list in docs/audit/venue-corrections.txt)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
