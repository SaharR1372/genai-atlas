"""
The second reviewer: an OpenAI model checks Claude's draft against the same source text.

Runs through the Codex CLI signed in with the maintainer's ChatGPT account (no API key).
OPENAI_MODEL overrides the model; otherwise Codex's own configured default is used.

If GPT is unavailable (usage limit, not installed, or signed out), the same review runs on Claude
(REVIEW_FALLBACK_MODEL, default opus), a different model from the drafter. After the first
GPT failure in a process, later reviews go straight to Claude. Each review records its model.
"""
from __future__ import annotations

import json
import os
import re

REVIEW_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["verdict", "in_scope", "issues", "notes"],
    "properties": {
        "verdict": {"type": "string", "enum": ["approve", "revise", "reject"]},
        "in_scope": {"type": "boolean"},
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["field", "problem", "paper_says"],
                "properties": {
                    "field": {"type": "string"},
                    "problem": {"type": "string"},
                    "paper_says": {"type": "string"},
                },
            },
        },
        "notes": {"type": "string"},
    },
}

INSTRUCTIONS = """You are the independent fact-checker for a curated research atlas of image generation,
image editing, and the visual representations behind them (2023 onward). Another model drafted an
atlas entry from the paper text below. Your job is to find what is wrong with it, not to praise it.

Check, field by field:
1. Every factual claim (numbers, model names, datasets, training details, comparisons, affiliations)
   must be supported by the paper text provided. Anything not in the text is an error, even if true.
2. Numbers must match the paper exactly, with the right baseline and setting.
3. Claims must not be stronger than the paper's own evidence ("state of the art", "first", "solves").
4. `limitations` must include what the paper concedes; if the paper concedes nothing, the draft must
   say so rather than invent limitations.
5. Scope: the atlas covers image generation and editing, image tokenizers/latent representations,
   unified understanding+generation models, vision foundation models and VLMs as they bear on
   generation, and medical image generation. Video, 3D, audio, and LLM-agent work are out of scope.
6. Tier: `emerging` is for new, promising, unproven work and, by the atlas's rules, only for papers
   under 12 months old (an older paper of that kind is filed as `strong-followup`); otherwise `strong-followup` needs a clear, well-evidenced
   advance on an established line; `watchlist` is for marginal papers.

The author's own judgements are allowed when they begin with "Our reading:"; `why_it_matters` is
always the author's view and needs no label. Both must still be consistent with the paper.

Verdict: `approve` only if there are no factual errors (minor style is not an issue). `revise` if
the errors are fixable from the text. `reject` if the paper is out of scope or not a substantive
contribution worth an atlas entry. For each issue, quote or closely paraphrase what the paper
actually says in `paper_says`. Use `notes` for anything else the author should weigh before
the entry is published, even when you approve: the author reads your notes at final approval.
In round 2 the draft has been revised in answer to your round-1 issues, which are given in
<your_previous_review>: check that each was fixed or that the author's `reason` shows the paper
supports the original wording."""

PREVIOUS_RULE = """This is what you wrote about the version before this one. Do not ask for the opposite of
what you asked there, unless your earlier point was wrong; then say so in the issue."""


def previous_block(previous: dict | None) -> str:
    """The reviewer's own last review, so that a second round does not contradict the first."""
    if not previous:
        return ""
    own = {k: previous.get(k) for k in ("verdict", "issues", "notes")}
    return (f"\n\n{PREVIOUS_RULE}\n<your_previous_review>\n"
            f"{json.dumps(own, indent=2, ensure_ascii=False)}\n</your_previous_review>")


FALLBACK_MODEL = os.environ.get("REVIEW_FALLBACK_MODEL") or "opus"
_gpt_down: str | None = None  # why GPT was given up on in this process, if it was


def review(paper_text: str, draft: dict, round_no: int, previous: dict | None = None) -> dict:
    """Fact-check the draft with GPT through the Codex CLI, or with Claude when GPT is unavailable."""
    payload = (f"{paper_text}\n\nReview round {round_no}. The draft entry:\n"
               f"<draft>\n{json.dumps(draft, indent=2, ensure_ascii=False)}\n</draft>"
               f"{previous_block(previous)}")
    return second_opinion(INSTRUCTIONS, payload)


def _down_reason(msg: str) -> str:
    """The failure in 200 characters, starting with when GPT is back if the message says so."""
    back = re.search(r"try again (?:at|in|after|on) [^\n]{1,60}", msg)
    return (f"{back.group(0).rstrip(' .')}; " if back else "") + msg[:200]


def second_opinion(instructions: str, payload: str, schema: dict | None = None) -> dict:
    """Run a review prompt on GPT (Codex CLI), falling back to Claude when GPT is unavailable.
    Shared by paper curation and by the organizer, so both get the same GPT-then-Claude
    behaviour and record which model actually reviewed."""
    global _gpt_down
    import shutil

    from .llm_cli import CLIError, claude_json, codex_json

    schema = schema or REVIEW_SCHEMA
    task = (instructions + "\n\nEverything to review is in the <stdin> block. "
            "Do not use any tools, files, or the web; judge only from that text. "
            "Reply with the JSON review only.")
    if _gpt_down is None and not shutil.which("codex"):
        _gpt_down = "codex not installed"
    if _gpt_down is None:
        try:
            result = codex_json(task, payload, schema)
            result["model"] = os.environ.get("OPENAI_MODEL") or "codex default"
            return result
        except CLIError as e:  # usage limit, signed out, or a codex failure
            _gpt_down = _down_reason(str(e))
            print(f"   GPT unavailable, reviewing with Claude {FALLBACK_MODEL}: {_gpt_down[:120]}")
    # claude_json raises UsageLimit itself if Claude is also out, which stops the run cleanly.
    result = claude_json(instructions, payload, "Review as instructed. Everything to review is on "
                         "stdin. Reply with the JSON review only.", schema, model=FALLBACK_MODEL)
    result["model"] = f"claude {FALLBACK_MODEL} (GPT unavailable: {_gpt_down[:80]})"
    return result
