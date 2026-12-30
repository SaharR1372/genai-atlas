#!/usr/bin/env python3
"""
Refresh citation counts for every atlas paper into data/citations.json.

Looked up on OpenAlex, first by the paper's arXiv DOI (exact). A paper OpenAlex files under its
published version instead is looked up by title, and accepted only when the normalized titles are
identical and the year is within one of the paper's. Looser title matching picked the wrong paper
(RAE matched a MeanFlow paper; Qwen-Image matched the 2023 Qwen language-model report).
Semantic Scholar was tried first and refuses unauthenticated lookups at any useful rate.

The whole refresh stops after --max-seconds, oldest counts first; the rest wait for the next run.
A count younger than --max-age days is kept; a failed lookup keeps the previous count. The file
is used only to choose which star the home-page sky map labels in each research line.

    python scripts/fetch_citations.py [--max-age 6]
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "citations.json"
API = "https://api.openalex.org/works"
LOW = 50
HEAD = {"User-Agent": "genai-atlas-citations"}


_deadline = float("inf")


def get(params: dict) -> list:
    url = API + "?" + urllib.parse.urlencode(params)
    for k in range(4):
        if time.monotonic() > _deadline:
            return []
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=60) as r:
                return json.load(r)["results"]
        except Exception:
            time.sleep(10 * (k + 1))
    return []


def months_old(ym: str) -> int:
    try:
        y, m = (int(x) for x in ym[:7].split("-"))
    except ValueError:
        return 0
    t = date.today()
    return (t.year - y) * 12 + t.month - m


def norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def by_doi(arxivs: list[str]) -> dict[str, int]:
    out = {}
    for k in range(0, len(arxivs), 40):
        chunk = arxivs[k:k + 40]
        f = "doi:" + "|".join("10.48550/arxiv." + a.lower() for a in chunk)
        for w in get({"filter": f, "per-page": 50, "select": "doi,cited_by_count"}):
            out[w["doi"].lower().split("arxiv.")[-1]] = int(w["cited_by_count"])
        time.sleep(1)
    return out


def by_title(title: str, year: int) -> int | None:
    hits = [w for w in get({"search": re.sub(r"[^\w\s-]", " ", title)[:200], "per-page": 8,
                             "select": "display_name,cited_by_count,publication_year"})
            if w.get("display_name") and norm(w["display_name"]) == norm(title)
            and abs((w.get("publication_year") or 0) - year) <= 1]
    return max((int(w["cited_by_count"]) for w in hits), default=None)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-age", type=int, default=6)
    ap.add_argument("--max-seconds", type=int, default=600)
    a = ap.parse_args()
    global _deadline
    _deadline = time.monotonic() + a.max_seconds
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    papers, year_month = {}, {}
    for f in sorted((ROOT / "data" / "papers").glob("*.yaml")):
        p = yaml.safe_load(f.read_text())
        if p.get("arxiv"):
            papers[p["id"]] = (str(p["arxiv"]), str(p["title"]), int(str(p["date"])[:4]))
            year_month[p["id"]] = str(p["date"])
    fresh = (date.today() - timedelta(days=a.max_age)).isoformat()
    due = [pid for pid in papers if not (old.get(pid) and old[pid].get("fetched", "") >= fresh)]
    # Oldest counts first; papers without a count (new, or never found on OpenAlex) come last.
    due.sort(key=lambda pid: (old.get(pid) or {}).get("fetched") or "9999")
    out = {pid: old[pid] for pid in papers if pid in old}
    doi = by_doi([papers[pid][0] for pid in due])
    done, failed, waiting = 0, [], 0
    for i, pid in enumerate(due):
        if time.monotonic() > _deadline:
            waiting = len(due) - i
            break
        arxiv, title, year = papers[pid]
        n, how = doi.get(arxiv.lower()), "openalex-arxiv-doi"
        # OpenAlex can split a paper into an arXiv record and a published one, the arXiv record
        # holding few citations, so a missing or low count is also looked up by exact title.
        # Titles under four words are never matched by title ("DINOv3" matched an empty record).
        if (n is None or n < LOW) and len(title.split()) >= 4:
            t = by_title(title, year)
            time.sleep(0.5)
            if t is not None and (n is None or t > n):
                n, how = t, "openalex-exact-title"
        # A zero for a paper older than six months is a lookup failure, not a count.
        if n == 0 and months_old(year_month[pid]) > 6:
            n = None
        if n is None:
            failed.append(pid)
            continue
        out[pid] = {"count": n, "fetched": date.today().isoformat(), "source": how}
        done += 1
    OUT.write_text(json.dumps(dict(sorted(out.items())), indent=1) + "\n")
    print(f"citations: {done} refreshed, {len(out)} known of {len(papers)}, {len(failed)} failed {failed[:10]}"
          + (f", {waiting} left for the next run (time limit)" if waiting else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
