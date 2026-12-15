#!/usr/bin/env python3
"""
Refresh citation counts for every atlas paper into data/citations.json (D035).

Looked up on OpenAlex, first by the paper's arXiv DOI (exact). A paper OpenAlex files under its
published version instead is looked up by title, and accepted only when the normalized titles are
identical and the year is within one of the paper's. Looser title matching picked the wrong paper
(RAE matched a MeanFlow paper; Qwen-Image matched the 2023 Qwen language-model report).
Semantic Scholar was tried first and refuses unauthenticated lookups at any useful rate.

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
HEAD = {"User-Agent": "genai-atlas-citations"}


def get(params: dict) -> list:
    url = API + "?" + urllib.parse.urlencode(params)
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=60) as r:
                return json.load(r)["results"]
        except Exception:
            time.sleep(10 * (k + 1))
    return []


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
    a = ap.parse_args()
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    papers = {}
    for f in sorted((ROOT / "data" / "papers").glob("*.yaml")):
        p = yaml.safe_load(f.read_text())
        if p.get("arxiv"):
            papers[p["id"]] = (str(p["arxiv"]), str(p["title"]), int(str(p["date"])[:4]))
    fresh = (date.today() - timedelta(days=a.max_age)).isoformat()
    due = [pid for pid in papers if not (old.get(pid) and old[pid].get("fetched", "") >= fresh)]
    out = {pid: old[pid] for pid in papers if pid in old}
    doi = by_doi([papers[pid][0] for pid in due])
    done, failed = 0, []
    for pid in due:
        arxiv, title, year = papers[pid]
        n, how = doi.get(arxiv.lower()), "openalex-arxiv-doi"
        if n is None:
            n, how = by_title(title, year), "openalex-exact-title"
            time.sleep(0.5)
        if n is None:
            failed.append(pid)
            continue
        out[pid] = {"count": n, "fetched": date.today().isoformat(), "source": how}
        done += 1
    OUT.write_text(json.dumps(dict(sorted(out.items())), indent=1) + "\n")
    print(f"citations: {done} refreshed, {len(out)} known of {len(papers)}, {len(failed)} failed {failed[:10]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
