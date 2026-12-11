"""
The second reviewer: an OpenAI model checks Claude's draft against the same source text.

Kept in its own module so the Anthropic and OpenAI code paths never mix. The model is
set by the OPENAI_MODEL environment variable (a GitHub repository variable in CI).
"""
from __future__ import annotations

import json
import os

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
6. Tier: `emerging` is for new, promising, unproven work; `strong-followup` needs a clear, well-evidenced
   advance on an established line; `watchlist` is for marginal papers.

Verdict: `approve` only if there are no factual errors (minor style is not an issue). `revise` if
the errors are fixable from the text. `reject` if the paper is out of scope or not a substantive
contribution worth an atlas entry. For each issue, quote or closely paraphrase what the paper
actually says in `paper_says`."""


def review(paper_text: str, draft: dict, round_no: int) -> dict:
    from openai import OpenAI

    client = OpenAI()
    model = os.environ.get("OPENAI_MODEL") or "gpt-5"
    resp = client.responses.create(
        model=model,
        instructions=INSTRUCTIONS,
        input=[{
            "role": "user",
            "content": [
                {"type": "input_text", "text": f"<paper>\n{paper_text}\n</paper>"},
                {"type": "input_text", "text": (
                    f"Review round {round_no}. The draft entry:\n"
                    f"<draft>\n{json.dumps(draft, indent=2, ensure_ascii=False)}\n</draft>"
                )},
            ],
        }],
        text={"format": {"type": "json_schema", "name": "atlas_review",
                         "schema": REVIEW_SCHEMA, "strict": True}},
    )
    result = json.loads(resp.output_text)
    result["model"] = model
    return result
