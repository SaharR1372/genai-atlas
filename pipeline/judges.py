"""
Claude's initial judges (D028): three independent checks on Claude's draft before GPT sees it.

Each judge is a separate `claude -p` call with its own prompt file in pipeline/judge_prompts/:
  - correctness: concepts, claims and numbers against the full paper text
  - clarity:     whether the prose is clear to its reader (sees only the draft, so it is cheap)
  - placement:   lines, sections and tier against the atlas's own lines and the papers in them
                 (sees the abstract and the atlas context, not the full text)

Their findings are pooled and handed to Claude for one revision; then GPT reviews (D026/D027).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import yaml

from . import config

PROMPTS = Path(__file__).parent / "judge_prompts"
JUDGE_MODEL = os.environ.get("CLAUDE_JUDGE_MODEL") or "haiku"   # D029: one tier below the drafter
NAMES = ["correctness", "clarity", "placement"]

JUDGE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["verdict", "findings", "notes"],
    "properties": {
        "verdict": {"type": "string", "enum": ["pass", "fix", "reject"]},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["field", "problem", "suggestion"],
                "properties": {
                    "field": {"type": "string"},
                    "problem": {"type": "string"},
                    "suggestion": {"type": "string"},
                },
            },
        },
        "notes": {"type": "string"},
    },
}


def prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text()


def _entry_only(draft: dict) -> dict:
    """The draft without its author's working fields."""
    return {k: v for k, v in draft.items() if k not in ("decision", "reason")}


def line_context(draft: dict, lines: list[dict]) -> str:
    """Every line's one-liner, plus core bet and current papers for the lines the draft assigns."""
    papers = {}
    for f in (config.DATA / "papers").glob("*.yaml"):
        d = yaml.safe_load(f.read_text()) or {}
        papers[d.get("id", f.stem)] = d
    out = ["All research lines:"]
    out += [f"- {l['id']}: {l['name']}. {l['one_line']}" for l in lines]
    for lid in draft.get("lines", []):
        f = config.DATA / "lines" / f"{lid}.yaml"
        if not f.exists():
            continue
        ld = yaml.safe_load(f.read_text()) or {}
        out.append(f"\n## {lid}: {ld.get('name', '')}\nCore bet: {ld.get('core_bet', '')}\n"
                   f"Status: {ld.get('status', '')}\nPapers in its arc:")
        in_arc = set()
        for a in ld.get("arc") or []:
            p = papers.get(a.get("paper"), {})
            in_arc.add(a.get("paper"))
            out.append(f"- {p.get('short', a.get('paper'))} ({p.get('date', '')}, {p.get('tier', '')},"
                       f" {a.get('role', '')}): {a.get('note', '')}")
        others = [p for pid, p in papers.items() if lid in (p.get("lines") or []) and pid not in in_arc]
        if others:
            out.append("Other papers that declare this line:")
            out += [f"- {p.get('short', p.get('id'))} ({p.get('date', '')}, {p.get('tier', '')}):"
                    f" {p.get('summary', '')}" for p in others]
    return "\n".join(out)


def run(name: str, draft: dict, paper_text: str, abstract: str, lines: list[dict]) -> dict:
    from .llm_cli import claude_json

    entry = json.dumps(_entry_only(draft), indent=2, ensure_ascii=False)
    if name == "correctness":
        stdin = f"{paper_text}\n\n<draft>\n{entry}\n</draft>"
    elif name == "clarity":
        stdin = f"<draft>\n{entry}\n</draft>"
    elif name == "placement":
        stdin = (f"<abstract>\n{abstract}\n</abstract>\n\n<draft>\n{entry}\n</draft>\n\n"
                 f"<atlas>\n{line_context(draft, lines)}\n</atlas>")
    else:
        raise ValueError(name)
    return claude_json(prompt(name), stdin,
                       "Judge the draft as instructed. Everything you need is on stdin.", JUDGE_SCHEMA,
                       model=JUDGE_MODEL)


def run_all(draft: dict, paper_text: str, abstract: str, lines: list[dict]) -> dict:
    return {n: run(n, draft, paper_text, abstract, lines) for n in NAMES}


def as_review(results: dict) -> dict:
    """Pool the judges' findings into the issues/notes shape claude_revise reads."""
    issues = [{"field": f["field"], "problem": f"[{n}] {f['problem']}", "paper_says": f["suggestion"]}
              for n, r in results.items() for f in r["findings"]]
    notes = " ".join(f"[{n}] {r['notes']}" for n, r in results.items() if r["notes"])
    return {"issues": issues, "notes": notes}
