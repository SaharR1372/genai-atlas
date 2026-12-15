#!/usr/bin/env python3
"""Check the built site (site/dist) for broken internal links, missing anchors and render smells.

Run after `npm run build` in site/. Exit status 1 if any internal link or anchor is broken.

  python3 scripts/check_site.py [--base /genai-atlas]

Checks:
- every href/src that points inside the site resolves to a file in dist/
- every #fragment on an internal link names an id on the target page
- root-absolute links carry the base path (the baseHref integration should add it)
- visible text has no `undefined`, `[object Object]`, `NaN` or `{{` (reported, not fatal:
  these words also occur in real prose, so read the context)
- every data entity that should have its own page has one (papers, lines, concepts,
  transitions) and every problem has an anchor on /problems
"""
from __future__ import annotations

import argparse
import collections
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "site" / "dist"


class Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.text: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        for k in ("href", "src"):
            if a.get(k) and not (tag == "link" and a.get("rel") in ("canonical", "alternate")):
                self.links.append(a[k])
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)

    def handle_data(self, data):
        if not self._skip:
            self.text.append(data)


def target_file(src: Path, path: str, base: str) -> Path | str | None:
    if path.startswith("/"):
        if not path.startswith(base + "/") and path != base:
            return "nobase"
        t = DIST / path[len(base):].lstrip("/")
    else:
        t = src.parent / path
    t = Path(os.path.normpath(t))
    for cand in (t / "index.html", t, Path(str(t) + ".html")):
        if cand.is_file():
            return cand
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="/genai-atlas")
    args = ap.parse_args()
    if not DIST.exists():
        print("site/dist missing: build the site first")
        return 2

    pages: dict[Path, Page] = {}
    for f in DIST.rglob("*.html"):
        p = Page()
        p.feed(f.read_text(errors="ignore"))
        pages[f.resolve()] = p

    broken: dict[str, list[str]] = collections.defaultdict(list)
    anchors: dict[str, list[str]] = collections.defaultdict(list)
    nobase: dict[str, list[str]] = collections.defaultdict(list)
    for f, p in pages.items():
        rel = str(f.relative_to(DIST.resolve()))
        for link in p.links:
            if re.match(r"^[a-z]+:", link) or link.startswith("//"):
                continue
            path, _, frag = link.partition("#")
            path = path.split("?")[0]
            if not path:
                tgt: Path | str | None = f
            else:
                tgt = target_file(f, path, args.base)
            if tgt == "nobase":
                nobase[link].append(rel)
            elif tgt is None:
                broken[link].append(rel)
            elif frag and isinstance(tgt, Path) and tgt.suffix == ".html":
                tp = pages.get(tgt.resolve())
                if tp is not None and frag not in tp.ids:
                    anchors[link].append(rel)

    smells = []
    smell = re.compile(r"\bundefined\b|\[object Object\]|\bNaN\b|\{\{")
    for f, p in pages.items():
        txt = re.sub(r"\s+", " ", " ".join(p.text))
        for m in smell.finditer(txt):
            smells.append((str(f.relative_to(DIST.resolve())), txt[max(0, m.start() - 70): m.end() + 50]))

    missing = []
    for kind, sub in (("papers", "papers"), ("lines", "lines"), ("concepts", "concepts"),
                      ("transitions", "transitions")):
        src = ROOT / "data" / kind if (ROOT / "data" / kind).exists() else ROOT / "content" / kind
        for y in sorted(src.glob("*.yaml")) + sorted(src.glob("*.mdx")):
            doc = yaml.safe_load(y.read_text()) or {} if y.suffix == ".yaml" else {}
            if kind == "papers" and doc.get("archived"):
                continue
            if kind == "transitions" and not doc.get("narrative"):
                continue  # only transitions with a narrative get their own page
            if not (DIST / sub / y.stem / "index.html").exists():
                missing.append(f"/{sub}/{y.stem}")
    for y in sorted((ROOT / "data" / "problems").glob("*.yaml")):
        medical = "medical" in ((yaml.safe_load(y.read_text()) or {}).get("sections") or [])
        where = "medical" if medical else "problems"
        page = pages.get((DIST / where / "index.html").resolve())
        if page is None or y.stem not in page.ids:
            missing.append(f"/{where}#{y.stem}")

    print(f"pages: {len(pages)}")
    for title, d in (("broken links", broken), ("missing anchors", anchors), ("links without base", nobase)):
        print(f"{title}: {len(d)}")
        for link, srcs in sorted(d.items()):
            print(f"  {link}  ({len(srcs)}x, e.g. {srcs[0]})")
    print(f"entities without a page: {len(missing)}")
    for m in missing:
        print(f"  {m}")
    print(f"render smells (read in context): {len(smells)}")
    for where, ctx in smells:
        print(f"  {where}: …{ctx}…")
    return 1 if (broken or anchors or nobase or missing) else 0


if __name__ == "__main__":
    sys.exit(main())
