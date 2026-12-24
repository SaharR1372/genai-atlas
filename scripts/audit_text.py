#!/usr/bin/env python3
"""
Audit phase 5: check and fix the atlas's long-form and structural text.

A document is a line, concept, transition (YAML plus its MDX if any), a problem, path, system,
relation file, or a benchmark result. Its claims about papers are checked against those papers'
atlas entries, which phase 4 corrected against full text. Results are numbers, so they are checked
against the paper's fetched full text instead.

  check (Haiku):  pipeline/judge_prompts/text.md          -> docs/audit/text/<doc>.check.json
  fix   (Sonnet): exact old->new edits for each error, then Haiku re-checks; edits are kept only if
                  no error remains and every file still parses; otherwise nothing changes and the
                  document is left for Opus                -> docs/audit/text/<doc>.fix.json

    python3 scripts/audit_text.py check --kind line
    python3 scripts/audit_text.py fix --kind line --workers 2
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import config, curate, sources  # noqa: E402
from pipeline.llm_cli import UsageLimit, claude_json  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import validate as _validate  # noqa: E402

_SCHEMAS = _validate.load_schema_store()


def schema_errors(path: str, text: str) -> list[str]:
    """Schema errors for a data/ YAML file's new text; [] when the file has no schema or is valid."""
    data = yaml.safe_load(text)  # raises on a parse error, for every YAML file
    parts = Path(path).parts
    if "data" not in parts or parts.index("data") + 1 >= len(parts) - 1:
        return []
    entry = _validate.DIR_SCHEMA_MAP.get(parts[parts.index("data") + 1])
    if entry is None:
        return []
    schema, shape = entry
    v = _validate.make_validator(schema, _SCHEMAS)
    items = data if shape == "array" and isinstance(data, list) else [data]
    return [e.message for item in items for e in v.iter_errors(item)]

# Working records stay on the machine that runs the checks; the updater keeps its own copy.
OUT = Path(os.environ.get("AUDIT_TEXT_DIR") or ROOT / "docs" / "audit" / "text")
CHECK_MODEL = os.environ.get("AUDIT_CHECK_MODEL") or "haiku"
FIX_MODEL = os.environ.get("AUDIT_REVISE_MODEL") or "sonnet"
KINDS = ["transition", "line", "concept", "problem", "path", "relation", "system", "result", "benchmark"]

FINDINGS = {"type": "array", "items": {
    "type": "object", "additionalProperties": False,
    "required": ["file", "quote", "check", "problem", "severity", "suggestion"],
    "properties": {"file": {"type": "string"}, "quote": {"type": "string"},
                   "check": {"type": "integer"}, "problem": {"type": "string"},
                   "severity": {"type": "string", "enum": ["error", "nuance"]},
                   "suggestion": {"type": "string"}}}}
CHECK_SCHEMA = {"type": "object", "additionalProperties": False,
                "required": ["verdict", "findings"],
                "properties": {"verdict": {"type": "string", "enum": ["pass", "fix"]},
                               "findings": FINDINGS}}
FIX_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["edits"],
              "properties": {"edits": {"type": "array", "items": {
                  "type": "object", "additionalProperties": False,
                  "required": ["file", "old", "new", "finding", "action"],
                  "properties": {"file": {"type": "string"}, "old": {"type": "string"},
                                 "new": {"type": "string"}, "finding": {"type": "string"},
                                 "action": {"type": "string", "enum": ["fixed", "rejected"]}}}}}}

RESULT_NOTE = """

This document is a benchmark result. <papers> holds the paper's full text, not only its entry.
Check that `value`, `setting`, `source` (table or section), `guidance`, `nfe`, `params` and
`caveat` match the paper exactly, and that the caveat states anything that makes the number not
comparable (different resolution, training budget, self-reported baseline)."""

FIX_SYSTEM = """You maintain the Generative Vision Atlas, which students and researchers learn
from. A fact-checker listed findings on one document. Fix each `error` finding with the smallest
exact text edit; fix a `nuance` only if it is a one-phrase change.

Return edits as {file, old, new}: `old` must be copied exactly from the file (whitespace and line
breaks included) and occur exactly once in it; keep `old` short, one sentence or one YAML value.
Keep YAML valid: if you edit a YAML value, keep its indentation and quoting. Keep the writing style.
Check each finding against <papers> first, then against <full_texts>, which holds the full text of
the papers the findings name. The entries in <papers> are summaries and can be silent on true facts:
if a full text supports the original wording, return an edit with old == new, action `rejected`,
and in `finding` quote the supporting sentence from the paper with its section or table.
Use only facts from <papers> and <full_texts>. Never add a number or claim they do not contain. Never add links to
ids not in <atlas>."""

PAPER_FIELDS = ["summary"]


def _y(p: Path) -> dict:
    return yaml.safe_load(p.read_text()) or {}


def documents(kinds: list[str]) -> list[dict]:
    docs = []
    for kind, d, mdx in [("transition", "transitions", "transitions"), ("line", "lines", "lines"),
                         ("concept", "concepts", "concepts"), ("problem", "problems", None),
                         ("path", "paths", None), ("relation", "relations", None),
                         ("system", "systems", None), ("result", "results", None),
                         ("benchmark", "benchmarks", None)]:
        if kind not in kinds:
            continue
        for f in sorted((config.DATA / d).glob("*.yaml")):
            files = [f]
            m = ROOT / "content" / (mdx or "-") / f"{f.stem}.mdx"
            if mdx and m.exists():
                files.append(m)
            docs.append({"id": f"{kind}-{f.stem}", "kind": kind, "files": files})
    return docs


def changed_since(since: str) -> set[Path]:
    """Files under data/ and content/ changed in commits since `since` (a date like 7.days or a
    git ref), plus uncommitted changes."""
    import subprocess
    rng = ["--since", since] if not re.match(r"^[0-9a-f]{7,40}$|^HEAD|^origin/", since) else [f"{since}..HEAD"]
    out = subprocess.run(["git", "log", *rng, "--name-only", "--format=", "--", "data", "content"],
                         capture_output=True, text=True, cwd=ROOT).stdout.split()
    out += subprocess.run(["git", "diff", "--name-only", "HEAD", "--", "data", "content"],
                          capture_output=True, text=True, cwd=ROOT).stdout.split()
    return {ROOT / f for f in out}


def archive_results(doc_id: str) -> None:
    """Move a document's earlier check/fix results aside, so it is checked afresh."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    for suffix in ("check", "fix"):
        f = OUT / f"{doc_id}.{suffix}.json"
        if f.exists():
            f.rename(OUT / f"{doc_id}.{suffix}-{stamp}.json")


def atlas_ids() -> tuple[set, set, set]:
    papers = {f.stem for f in (config.DATA / "papers").glob("*.yaml")}
    lines = {f.stem for f in (config.DATA / "lines").glob("*.yaml")}
    archived = {f.stem for f in (config.DATA / "archive" / "papers").glob("*.yaml")}
    return papers, lines, archived


def cited(text: str, papers: set) -> list[str]:
    return sorted(p for p in papers if re.search(rf"(?<![\w-]){re.escape(p)}(?![\w-])", text))


def entry_text(pid: str) -> str:
    d = _y(config.DATA / "papers" / f"{pid}.yaml")
    ex = d.get("explained") or {}
    body = "\n".join(f"{k}: {ex[k]}" for k in curate.EXPLAINED_FIELDS if ex.get(k))
    orgs = ", ".join(d.get("orgs") or []) or "not recorded"
    return (f"## {pid} — {d.get('title')} ({str(d.get('date', ''))[:7]})\norgs (affiliations, from the paper's "
            f"metadata): {orgs}\nsummary: {d.get('summary', '')}\n{body}")


def site_pages() -> list[str]:
    """Top-level site pages, so links to them are not reported as stale."""
    return sorted(f"/{f.stem}" for f in (ROOT / "site" / "src" / "pages").glob("*.astro") if f.stem != "index")


def stdin_for(doc: dict) -> str:
    papers, lines, archived = atlas_ids()
    text = "\n\n".join(f"### FILE {f.relative_to(ROOT)}\n{f.read_text()}" for f in doc["files"])
    ids = cited(text, papers)
    blocks = [entry_text(p) for p in ids]
    if doc["kind"] == "result":
        pid = _y(doc["files"][0]).get("paper")
        p = _y(config.DATA / "papers" / f"{pid}.yaml")
        if p.get("arxiv"):
            src = sources.fetch(str(p["arxiv"]), p.get("abstract", ""))
            blocks.append(f"## FULL TEXT of {pid} ({src.depth})\n{src.text}")
    other = {d: sorted(f.stem for f in (config.DATA / d).glob("*.yaml"))
             for d in ("concepts", "problems", "transitions", "systems", "benchmarks")}
    atlas = (f"papers: {', '.join(sorted(papers))}\nlines: {', '.join(sorted(lines))}\n" +
             "".join(f"{d}: {', '.join(v)}\n" for d, v in other.items()) +
             f"archived (removed, must not be linked): {', '.join(sorted(archived))}\n" +
             f"site pages (valid link targets): {', '.join(site_pages())}")
    return (f"<document>\n{text}\n</document>\n\n<papers>\n" + "\n\n".join(blocks) +
            f"\n</papers>\n\n<atlas>\n{atlas}\n</atlas>")


VERIFIED_NOTE = """

<verified> lists claims that were confirmed against a cited paper's full text, with the quote.
Do not report those claims again unless the document's wording goes beyond the quote."""
MAX_FULL = 60_000


def aliases() -> dict:
    """Names a finding may use for a paper: its id and each part of its short name."""
    out = {}
    for f in (config.DATA / "papers").glob("*.yaml"):
        short = str(_y(f).get("short") or "")
        names = {f.stem} | {n.strip() for n in re.split(r"[/(),]", short) if len(n.strip()) >= 3}
        out[f.stem] = names
    return out


def first_paper(text: str, names: dict) -> str | None:
    best = None
    for pid, ns in names.items():
        for n in ns:
            m = re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", text)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), pid)
    return best[1] if best else None


def full_texts(findings: list) -> str:
    """Full text of the paper each finding is mainly about (at most 6), for the fixer.
    Findings usually name papers by short name ("SD3", "the RAE entry"), so match those too."""
    names = aliases()
    ids = []
    for f in findings:
        pid = first_paper(f["problem"], names) or first_paper(f["quote"], names)
        if pid and pid not in ids:
            ids.append(pid)
    out = []
    for pid in ids[:6]:
        p = _y(config.DATA / "papers" / f"{pid}.yaml")
        if p.get("arxiv"):
            src = sources.fetch(str(p["arxiv"]), p.get("abstract", ""))
            out.append(f"## FULL TEXT of {pid}\n{src.text[:MAX_FULL]}")
    return "\n\n".join(out)


def check(doc: dict, stdin: str | None = None, verified: list | None = None) -> dict:
    system = (ROOT / "pipeline" / "judge_prompts" / "text.md").read_text()
    if verified:
        system += VERIFIED_NOTE
        stdin = (stdin or stdin_for(doc)) + "\n\n<verified>\n" + json.dumps(verified, indent=1, ensure_ascii=False) + "\n</verified>"
    if doc["kind"] == "result":
        system += RESULT_NOTE
    return claude_json(system, stdin or stdin_for(doc), "Check the document as instructed. Everything is on stdin.",
                       CHECK_SCHEMA, model=CHECK_MODEL)


def apply_edits(doc: dict, edits: list) -> tuple[dict, list]:
    """Return {path: new_text} for the edited files and a list of edits that could not apply."""
    texts = {str(f.relative_to(ROOT)): f.read_text() for f in doc["files"]}
    bad = []
    for e in edits:
        if e["action"] != "fixed" or e["old"] == e["new"]:
            continue
        key = next((k for k in texts if k.endswith(e["file"]) or e["file"].endswith(k)), None)
        if key is None or texts[key].count(e["old"]) != 1:
            bad.append(e)
            continue
        new = texts[key].replace(e["old"], e["new"])
        if key.endswith(".yaml"):
            # Check each edit on its own, so one edit that breaks the YAML costs only itself.
            try:
                errs = schema_errors(key, new)
            except yaml.YAMLError as err:
                errs = [str(err)]
            if errs:
                bad.append({**e, "error": errs[0][:200]})
                continue
        texts[key] = new
    return texts, bad


def fix(doc: dict) -> dict:
    first = json.loads((OUT / f"{doc['id']}.check.json").read_text())
    log = {"doc": doc["id"], "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "fix_model": FIX_MODEL, "check_model": CHECK_MODEL, "rounds": []}
    findings = [f for f in first["findings"] if f["severity"] == "error"] + \
               [f for f in first["findings"] if f["severity"] == "nuance"]
    if not any(f["severity"] == "error" for f in findings):
        log.update(outcome="no errors", written=False)
        return log
    originals = {f: f.read_text() for f in doc["files"]}
    stdin = stdin_for(doc)
    verified = []
    try:
        for rnd in (1, 2):
            full = full_texts([f for f in findings if f["severity"] == "error"])
            out = claude_json(FIX_SYSTEM, stdin + f"\n\n<full_texts>\n{full}\n</full_texts>"
                              f"\n\n<findings>\n{json.dumps(findings, indent=1, ensure_ascii=False)}\n</findings>",
                              "Return the edits as instructed. Everything is on stdin.", FIX_SCHEMA, model=FIX_MODEL)
            verified += [{"claim": e["old"], "evidence": e["finding"]} for e in out["edits"] if e["action"] == "rejected"]
            texts, bad = apply_edits(doc, out["edits"])
            for k, t in texts.items():
                (ROOT / k).write_text(t)
            chk = check(doc, verified=verified)
            log["rounds"].append({"edits": out["edits"], "unapplied": bad, "check": chk})
            errors = [f for f in chk["findings"] if f["severity"] == "error"]
            if not errors:
                break
            findings = errors
            stdin = stdin_for(doc)
        ok = not errors
    except Exception:
        for f, t in originals.items():
            f.write_text(t)
        raise
    if not ok:
        for f, t in originals.items():
            f.write_text(t)
    log.update(outcome="written" if ok else "needs-opus", written=ok, left=chk["findings"])
    return log


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["check", "fix"])
    ap.add_argument("--kind", action="append", default=[])
    ap.add_argument("--ids", nargs="*", default=[])
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--changed-since", metavar="WHEN",
                    help="only documents whose files changed since WHEN (e.g. 7.days, a commit); "
                         "with `check`, their earlier results are archived so they are re-checked")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    docs = documents(args.kind or KINDS)
    if args.ids:
        docs = [d for d in docs if d["id"] in args.ids]
    if args.changed_since:
        changed = changed_since(args.changed_since)
        docs = [d for d in docs if any(f in changed for f in d["files"])]
        if args.step == "check":
            for d in docs:
                archive_results(d["id"])
    suffix = "check" if args.step == "check" else "fix"
    todo = [d for d in docs if not (OUT / f"{d['id']}.{suffix}.json").exists()
            and (args.step == "check" or (OUT / f"{d['id']}.check.json").exists())]
    print(f"{args.step}: {len(todo)} to do")
    stop = False

    def work(d):
        nonlocal stop
        if stop:
            return
        try:
            r = check(d) if args.step == "check" else fix(d)
        except UsageLimit as e:
            stop = True
            print(f"usage limit reached; stopping. Resume later with the same command. ({str(e)[:120]})")
            return
        except Exception as e:  # noqa: BLE001
            print(f"  {d['id']}: error {type(e).__name__}: {str(e)[:200]}")
            return
        (OUT / f"{d['id']}.{suffix}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n")
        if args.step == "check":
            n = sum(f["severity"] == "error" for f in r["findings"])
            print(f"  {d['id']:50} {r['verdict']:5} errors={n} nuances={len(r['findings']) - n}")
        else:
            print(f"  {d['id']:50} {r['outcome']}")

    # fix runs one document at a time per file set; documents never share files, so workers are safe
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(work, todo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
