"""
Queue one specific paper by arXiv id, ahead of everything discovered automatically (D034).

    python -m pipeline.add 2406.06525 [--foundational]

Writes a candidate to data/monitor/candidates/ and prints its stem. Curate it right away with
`python -m pipeline.curate --only <stem>`; otherwise the daily run picks it up first. The paper
still goes through the full review chain: nothing about it is trusted because a person asked.
`--foundational` marks a pre-2023 paper the teaching path needs, so its date is not held
against it (D031).
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.parse
import urllib.request

from . import config, discover, run


def fetch_meta(arxiv: str) -> discover.Candidate:
    url = f"{discover.ARXIV_API}?{urllib.parse.urlencode({'id_list': arxiv, 'max_results': 1})}"
    discover._throttle()
    with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 - fixed arXiv host
        found = discover._parse_feed(r.read().decode(), "manual")
    if not found:
        raise SystemExit(f"arXiv has no paper {arxiv}")
    return found[0]


class _Added:  # the shape run.write_candidate expects
    def __init__(self, c, foundational: bool):
        self.candidate, self.score, self.sections = c, 99.0, ["generation"]
        self.reasons = ["added by hand" + (" (foundational)" if foundational else "")]


def add(arxiv: str, foundational: bool = False) -> str:
    from .curate import known_arxiv
    arxiv = re.sub(r"v\d+$", "", arxiv.strip().removeprefix("arXiv:"))
    if arxiv in known_arxiv():
        raise SystemExit(f"{arxiv} is already in the atlas (published or archived); "
                         f"use `python -m pipeline.curate --requeue <paper-id>` to re-curate it")
    stem = run.write_candidate(_Added(fetch_meta(arxiv), foundational))
    if foundational:
        import yaml
        p = config.CANDIDATES / f"{stem}.yaml"
        doc = yaml.safe_load(p.read_text())
        doc["_review"]["foundational"] = True
        p.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100))
    return stem


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("arxiv", nargs="+")
    ap.add_argument("--foundational", action="store_true")
    args = ap.parse_args()
    for a in args.arxiv:
        print(add(a, args.foundational))
    return 0


if __name__ == "__main__":
    sys.exit(main())
