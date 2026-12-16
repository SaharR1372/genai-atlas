"""
Keep the comparison tables (/compare) current: record a paper's own headline numbers on the
atlas's benchmarks (data/benchmarks/) as result entries (data/results/).

The tables were filled by hand and nothing added to them as papers arrived. This step proposes
entries from the paper's own text and keeps only what the text itself shows:

  1. Benchmarks: those the fetched full text mentions (by the patterns in BENCH_PATTERNS) and the
     paper has no result on yet.
  2. Claude (Sonnet) sees the benchmark's protocol and the passages around the mentions, and
     proposes at most two results per benchmark for the paper's OWN method, each with an exact
     quote (a sentence or a table row) that contains the number.
  3. Dropped mechanically: a quote not in the fetched text (after whitespace normalization), or a
     quote that does not contain the value (GenEval may be written on a 0-100 scale).
  4. Claude (Haiku) judges whether the quote, in its passage, reports that number for this
     paper's own method under the stated benchmark protocol, setting and guidance.
  5. Passing results are written to data/results/, kept only if the atlas still validates.

Every decision is logged in data/monitor/results/<paper>.json, and a logged paper is not
reconsidered.

Usage:  python -m pipeline.results [--max N] [--only PAPER_ID ...] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime, timezone

import yaml

from . import config
from .relate import norm

PROPOSER = os.environ.get("RESULTS_MODEL") or "sonnet"
JUDGE = os.environ.get("RESULTS_JUDGE_MODEL") or "haiku"
MAX_PER_DAY = int(os.environ.get("RESULTS_MAX_PER_DAY") or 3)
MAX_PER_BENCHMARK = 2
PASSAGES_PER_BENCHMARK = 6
RADIUS = 1400
MIN_QUOTE = 12
LOG_DIR = config.DATA / "monitor" / "results"
OUT_DIR = config.DATA / "results"

# How a fetched text shows that it reports a benchmark: all patterns of a list must match.
BENCH_PATTERNS = {
    "imagenet256-gfid": [r"FID", r"ImageNet[^\n]{0,60}256|256\s*[×x]\s*256"],
    "imagenet256-rfid": [r"rFID|reconstruction FID", r"ImageNet"],
    "geneval": [r"GenEval"],
    "dpg-bench": [r"DPG"],
}
# Where to look for the numbers.
HIT_PATTERNS = {
    "imagenet256-gfid": r"gFID|FID",
    "imagenet256-rfid": r"rFID|reconstruction FID",
    "geneval": r"GenEval",
    "dpg-bench": r"DPG",
}
GUIDANCE_PATTERN = r"(?i)autoguidance|guidance scale|classifier-free|\bCFG\b|guidance interval"
GUIDANCE_PASSAGES = 4
SHORT = {"imagenet256-gfid": "gfid", "imagenet256-rfid": "rfid", "geneval": "geneval", "dpg-bench": "dpg"}
UNIT_SCALE = {"geneval"}  # stored on a 0-1 scale; papers write 0.84 or 84
PERCENT_SCALE = {"dpg-bench"}  # stored on a 0-100 scale; papers write 84.2 or 0.842
NO_GUIDANCE = {"imagenet256-rfid"}  # reconstruction: no sampler, so no guidance column


# --------------------------------------------------------------------------- text helpers

def benchmarks_in(text: str, todo: list[str]) -> list[str]:
    return [b for b in todo if b in BENCH_PATTERNS and all(re.search(p, text) for p in BENCH_PATTERNS[b])]


def passages(text: str, bench: str) -> list[str]:
    out, last = [], -10 ** 9
    for m in re.finditer(HIT_PATTERNS[bench], text):
        if m.start() - last < RADIUS:
            continue
        out.append(text[max(0, m.start() - RADIUS // 2):m.start() + RADIUS])
        last = m.start()
        if len(out) == PASSAGES_PER_BENCHMARK:
            break
    return out


def guidance_passages(text: str) -> list[str]:
    out, last = [], -10 ** 9
    for m in re.finditer(GUIDANCE_PATTERN, text):
        if m.start() - last < 700:
            continue
        out.append(text[max(0, m.start() - 350):m.start() + 450])
        last = m.start()
        if len(out) == GUIDANCE_PASSAGES:
            break
    return out


def numbers(s: str) -> list[float]:
    return [float(x) for x in re.findall(r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])", s)]


def value_in_quote(value: float, quote: str, bench: str) -> bool:
    nums = numbers(quote)
    if any(abs(n - value) < 1e-9 for n in nums):
        return True
    if bench in UNIT_SCALE:
        return any(abs(n / 100 - value) < 1e-9 for n in nums)
    if bench in PERCENT_SCALE:
        return any(abs(n * 100 - value) < 1e-6 for n in nums)
    return False


def quote_ok(quote: str, ntext: str) -> bool:
    q = norm(quote)
    return len(q) >= MIN_QUOTE and q in ntext


def normalize_value(r: dict) -> dict:
    """GenEval is stored 0-1 and DPG-Bench 0-100; a proposal on the other scale is converted."""
    if r["benchmark"] in UNIT_SCALE and r["value"] > 1:
        r = {**r, "value": round(r["value"] / 100, 4)}
    if r["benchmark"] in PERCENT_SCALE and r["value"] <= 1:
        r = {**r, "value": round(r["value"] * 100, 2)}
    if r["benchmark"] in NO_GUIDANCE:
        r = {**r, "guidance": "n/a"}
    return r


# --------------------------------------------------------------------------- models

RESULT_FIELDS = {
    "benchmark": {"type": "string"},
    "value": {"type": "number"},
    "setting": {"type": "string"},
    "source": {"type": "string"},
    "guidance": {"type": "string"},
    "budget": {"type": ["string", "null"]},
    "params": {"type": ["string", "null"]},
    "nfe": {"type": ["integer", "null"]},
    "caveat": {"type": ["string", "null"]},
    "quote": {"type": "string"},
    "guidance_quote": {"type": "string"},
}
PROPOSAL_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["results"],
    "properties": {"results": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": list(RESULT_FIELDS),
        "properties": RESULT_FIELDS}}},
}

SYSTEM = """You record a research paper's own headline benchmark numbers for a comparison table.
You get the paper's atlas entry, the benchmarks with their protocol, and passages from the paper
around each benchmark's mentions (tables come one cell per line).

For each benchmark, record at most two results, and only for THIS paper's own method (never a
baseline or another paper's row): its best headline configuration, and for ImageNet gFID also its
no-guidance number when the paper reports one. Skip a benchmark when the paper's setting does not
match the protocol (another resolution, another dataset, text-to-image instead of class-conditional
ImageNet, a re-measured baseline, a toy scale). An empty list is a good answer.

Fields:
- value: the number exactly as printed (GenEval may be printed 0-1 or 0-100; copy it as printed).
- setting: model variant and size, latent or tokenizer, resolution; short.
- source: where it is, e.g. "Table 2" or "Section 4.2".
- guidance: the guidance method AND scale as the paper states them ("CFG 1.5", "AutoGuidance",
  "CFG with guidance interval", "none"); "not stated" if the text does not say. For GenEval and
  DPG write "n/a" unless the paper states a guidance scale.
- budget: training epochs or steps; params: generator parameters; nfe: sampling steps; null if the
  passages do not state them. Never guess.
- caveat: one or two sentences on why the number may not be comparable to other papers' rows
  (stronger guidance, longer training, prompt rewriting, class-balanced sampling, a different
  reference set), only when the passages show it; else null.
- quote: an exact copy, character for character, of a sentence or a table row from a passage that
  contains the value. For a table row, copy the row's cells in order, separated by single spaces.
  Never paraphrase and never join text from two places.
- guidance_quote: an exact copy of the sentence that states the guidance method or scale for this
  result (often in an implementation or appendix passage), or "" when the guidance is "none",
  "n/a" or "not stated"."""

JUDGE_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["verdicts"],
    "properties": {"verdicts": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["index", "supported", "reason"],
        "properties": {"index": {"type": "integer"}, "supported": {"type": "boolean"},
                       "reason": {"type": "string"}}}}},
}

JUDGE_SYSTEM = """You check benchmark numbers recorded for a comparison table. For each numbered
claim you get the paper, the benchmark and its protocol, the recorded value, setting and guidance,
the quote offered as evidence and the passage around it. `supported` is true only if, read in its
passage, the quote reports that value for the paper's OWN method (not a baseline or another
paper), on that benchmark under its protocol, and the recorded guidance and setting do not
contradict the passage or the guidance quote. "not stated" is an acceptable guidance label when
neither shows the guidance; it is not a reason to reject. A baseline's number, a different resolution or dataset, an ablation row
presented as the headline, or a wrong guidance label is not supported."""


def _claude(system: str, stdin: str, prompt: str, schema: dict, model: str) -> dict:
    from .llm_cli import claude_json
    return claude_json(system, stdin, prompt + " Everything you need is on stdin.", schema, model=model)


def propose(stdin: str) -> dict:
    return _claude(SYSTEM, stdin, "Record this paper's own results on these benchmarks.", PROPOSAL_SCHEMA, PROPOSER)


def judge(stdin: str) -> dict:
    return _claude(JUDGE_SYSTEM, stdin, "Judge each claim.", JUDGE_SCHEMA, JUDGE)


# --------------------------------------------------------------------------- one paper

def load_benchmarks() -> dict[str, dict]:
    return {f.stem: yaml.safe_load(f.read_text()) for f in sorted((config.DATA / "benchmarks").glob("*.yaml"))}


def existing() -> dict[str, set[str]]:
    have: dict[str, set[str]] = {}
    for f in OUT_DIR.glob("*.yaml"):
        r = yaml.safe_load(f.read_text()) or {}
        have.setdefault(r.get("paper"), set()).add(r.get("benchmark"))
    return have


def context(paper: dict, benches: dict, todo: list[str], text: str) -> str:
    out = [f"<paper id='{paper['id']}'>\nTitle: {paper.get('title')}\nShort: {paper.get('short')}\n"
           f"Summary: {paper.get('summary', '')}\n</paper>\n"]
    for b in todo:
        d = benches[b]
        out.append(f"<benchmark id='{b}'>\nName: {d.get('name')}\nMetric: {d.get('metric')} "
                   f"({'higher' if d.get('higher_is_better') else 'lower'} is better)\nProtocol: {d.get('notes')}")
        for p in passages(text, b):
            out.append(f"<passage>\n{p}\n</passage>")
        if b == "imagenet256-gfid":
            for p in guidance_passages(text):
                out.append(f"<guidance-passage>\n{p}\n</guidance-passage>")
        out.append("</benchmark>\n")
    return "\n".join(out)


def passage_around(text: str, quote: str) -> str:
    ntext = norm(text)
    i = ntext.find(norm(quote))
    return ntext[max(0, i - 900):i + len(norm(quote)) + 600] if i >= 0 else ""


def result_id(pid: str, bench: str, guidance: str, taken: set[str]) -> str:
    base = f"res-{pid}-{SHORT.get(bench, bench)}" + ("-ng" if guidance.strip().lower() == "none" else "")
    rid, n = base, 2
    while rid in taken or (OUT_DIR / f"{rid}.yaml").exists():
        rid, n = f"{base}-{n}", n + 1
    taken.add(rid)
    return rid


def entry(pid: str, r: dict, rid: str) -> dict:
    g = r["guidance"].strip()
    return {"id": rid, "type": "result", "paper": pid, "benchmark": r["benchmark"], "value": r["value"],
            "setting": r["setting"].strip(), "source": r["source"].strip(),
            "guidance": None if g.lower() in ("n/a", "") else g,
            "budget": r.get("budget"), "params": r.get("params"), "nfe": r.get("nfe"),
            "self_reported_baseline": False, "caveat": r.get("caveat")}


def results_one(pid: str, papers: dict, text: str, dry_run: bool = False) -> dict:
    paper = papers[pid]
    benches = load_benchmarks()
    log = {"paper": pid, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "models": {"proposer": PROPOSER, "judge": JUDGE}, "steps": []}
    have = existing().get(pid, set())
    todo = benchmarks_in(text, [b for b in benches if b not in have])
    log["benchmarks"] = todo
    kept: list[dict] = []
    if todo:
        prop = propose(context(paper, benches, todo, text))
        log["steps"].append({"step": "propose", "output": prop})
        ntext = norm(text)
        survivors, dropped, per = [], [], {}
        for r in prop["results"]:
            why = None
            if r["benchmark"] not in todo:
                why = "benchmark not among those asked"
            elif not quote_ok(r["quote"], ntext):
                why = "quote not found verbatim in the paper text"
            elif not value_in_quote(r["value"], r["quote"], r["benchmark"]):
                why = "the quote does not contain the value"
            elif r.get("guidance_quote") and not quote_ok(r["guidance_quote"], ntext):
                why = "guidance quote not found verbatim in the paper text"
            elif per.get(r["benchmark"], 0) >= MAX_PER_BENCHMARK:
                why = "more than two results for one benchmark"
            if why:
                dropped.append({**r, "why": why})
            else:
                per[r["benchmark"]] = per.get(r["benchmark"], 0) + 1
                survivors.append(normalize_value(r))
        log["dropped"] = dropped
        if survivors:
            claims = []
            for i, r in enumerate(survivors):
                claims.append(f"<claim index='{i}'>\nPaper: {paper.get('title')} ({paper.get('short')})\n"
                              f"Benchmark: {benches[r['benchmark']].get('name')}. Protocol: {benches[r['benchmark']].get('notes')}\n"
                              f"Recorded value: {r['value']}\nSetting: {r['setting']}\nGuidance: {r['guidance']}\n"
                              f"Quote: {r['quote']}\nPassage: {passage_around(text, r['quote'])}\n"
                              f"Guidance quote: {r.get('guidance_quote') or '(none)'}\n</claim>")
            verdict = judge("\n".join(claims))
            log["steps"].append({"step": "judge", "output": verdict})
            ok = {v["index"] for v in verdict["verdicts"] if v["supported"]}
            kept = [r for i, r in enumerate(survivors) if i in ok]
            log["rejected_by_judge"] = [r for i, r in enumerate(survivors) if i not in ok]
    taken: set[str] = set()
    entries = [entry(pid, r, result_id(pid, r["benchmark"], r["guidance"], taken)) for r in kept]
    log["results"] = entries
    outcome = "no-change" if not entries else ("applied (dry run)" if dry_run else None)
    if outcome is None:
        written = []
        for e in entries:
            f = OUT_DIR / f"{e['id']}.yaml"
            f.write_text(yaml.safe_dump(e, sort_keys=False, allow_unicode=True, width=100))
            written.append(f)
        from .organize import validates
        good, out = validates()
        if good:
            outcome = "applied"
        else:
            for f in written:
                f.unlink()
            outcome, log["error"] = "reverted", out[-500:]
    log["outcome"] = outcome
    if not dry_run:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        (LOG_DIR / f"{pid}.json").write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n")
    return log


def todo(papers: dict, only: list[str] | None = None) -> list[str]:
    if only:
        return [p for p in only if p in papers]
    ids = [p for p in papers if not (LOG_DIR / f"{p}.json").exists()]
    return sorted(ids, key=lambda p: str(papers[p].get("date") or ""), reverse=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=MAX_PER_DAY)
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    from .llm_cli import UsageLimit, available
    from .sources import fetch
    if available():
        print("Results skipped: claude not installed.")
        return 0
    os.environ.setdefault("CLAUDE_EFFORT", "medium")
    papers = {f.stem: yaml.safe_load(f.read_text()) or {} for f in sorted((config.DATA / "papers").glob("*.yaml"))}
    papers = {p.get("id", k): p for k, p in papers.items()}
    queue = todo(papers, args.only)
    print(f"Results: {len(queue)} papers without result decisions; doing {min(len(queue), args.max)}.")
    added = 0
    for pid in queue[:args.max]:
        try:
            src = fetch(str(papers[pid].get("arxiv") or ""), str(papers[pid].get("abstract") or ""))
            if src.depth != "full-text":
                print(f"   {pid}: skipped, no full text")
                continue
            log = results_one(pid, papers, src.text, args.dry_run)
        except UsageLimit as e:
            print(f"   {pid}: stopped, usage limit reached; the rest wait for the next run. {str(e)[:160]}")
            return 3
        except Exception as e:  # noqa: BLE001 - one paper must not stop the run
            print(f"   {pid}: error {type(e).__name__}: {str(e)[:200]}")
            continue
        added += len(log["results"]) if log["outcome"] == "applied" else 0
        print(f"   {pid}: {log['outcome']}, {len(log['results'])} results on {log['benchmarks']}")
    print(f"Results: {added} results added.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
