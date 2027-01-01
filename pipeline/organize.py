"""
Place published papers into the atlas's structure: the step curation leaves undone.

Curation (curate.py) publishes a paper with the research lines it belongs to, but it never puts
the paper into a line's story (its `arc`), and never tags which concepts it uses (`axes`). Left
alone, the atlas drifts back into a list: papers that "belong" to a line but are missing from it.

For each paper that needs it, the same review chain as curation runs:
  1. Claude (Opus) proposes: for each relevant line, whether the paper joins the arc, in which
     role, with a one-sentence note; and which concepts the paper uses or introduces.
  2. GPT reviews the proposal against the paper's checked atlas entry (Claude Opus when GPT is
     unavailable). Up to two rounds; Claude revises in between.
  3. Claude (Opus) gives final approval, engaging with the reviewer's notes.
  4. The approved change is applied, and kept only if the atlas still validates.

Every decision, including "leave it out of the arc", is logged in data/monitor/organize/<paper>.json
so the same paper is not reconsidered every day. Ideas the models raise that need a person or a
bigger change (a new concept, a new line, a line whose status looks stale) are logged as
`suggestions` and listed by the daily health check; they are never applied automatically.

Usage:  python -m pipeline.organize [--max N] [--only PAPER_ID ...] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path

import yaml

from . import config

MODEL = os.environ.get("ORGANIZE_MODEL") or "opus"
MAX_PER_DAY = int(os.environ.get("ORGANIZE_MAX_PER_DAY") or 3)
REVIEW_ROUNDS = 2
LOG_DIR = config.DATA / "monitor" / "organize"
ROLES = ["precursor", "origin", "evidence", "improvement", "scaling", "hybrid", "challenge", "open"]
AXIS_KEYS = ["representation", "objective", "architecture", "conditioning", "training-signal",
             "inference", "evaluation"]


# --------------------------------------------------------------------------- atlas state

def _load(d: Path) -> dict[str, dict]:
    return {f.stem: yaml.safe_load(f.read_text()) or {} for f in sorted(d.glob("*.yaml"))}


def atlas() -> dict:
    return {"papers": _load(config.DATA / "papers"), "lines": _load(config.DATA / "lines"),
            "concepts": _load(config.DATA / "concepts")}


def needs(paper: dict, lines: dict) -> list[str]:
    """What is missing for this paper: 'arc' if a declared line's arc lacks it, 'axes' if untagged."""
    out = []
    for lid in paper.get("lines") or []:
        arc = (lines.get(lid) or {}).get("arc") or []
        if paper["id"] not in [s["paper"] for s in arc]:
            out.append("arc")
            break
    # Metric tags (`evaluation`) come from a separate pass; a paper with only those is still untagged.
    if not any(v for k, v in (paper.get("axes") or {}).items() if k != "evaluation"):
        out.append("axes")
    return out


HELD_RETRY_DAYS = 3


def decided(pid: str, today: date | None = None) -> bool:
    """A paper with a logged decision is not reconsidered. A held one gets one retry after a few
    days (the reviewers' notes from the first try are in its log)."""
    f = LOG_DIR / f"{pid}.json"
    if not f.exists():
        return False
    log = json.loads(f.read_text())
    if log.get("outcome") == "held" and not log.get("retried"):
        started = date.fromisoformat(log["started"][:10])
        return ((today or date.today()) - started).days < HELD_RETRY_DAYS
    return True


def candidates(state: dict, only: list[str] | None = None) -> list[str]:
    papers, lines = state["papers"], state["lines"]
    if only:
        return [p for p in only if p in papers]
    arc_first, axes_only = [], []
    for pid, p in papers.items():
        n = needs(p, lines)
        if not n or decided(pid):
            continue
        (arc_first if "arc" in n else axes_only).append(pid)
    # newest publications first: today's paper is organized the day it lands
    key = lambda pid: str((papers[pid].get("status") or {}).get("verified_on") or papers[pid].get("date") or "")
    return sorted(arc_first, key=key, reverse=True) + sorted(axes_only, key=key, reverse=True)


# --------------------------------------------------------------------------- prompts

EVALUATION_RULE = """The `evaluation` axis is different from the other axes: it records which metrics or
   kinds of benchmark a paper's results are measured with, or which ones it proposes or studies. Such
   a tag does not have to be central to the method. The paper's existing evaluation tags come from a
   separate pass over the papers: keep them, also when the entry does not name the metric, and remove
   one only if the entry contradicts it. Add one only if the entry supports it."""

ROLE_RULE = """The roles: precursor (before the idea), origin (the idea), evidence (tests it), improvement
  (changes it), scaling (takes it to scale), hybrid (combines it with another line's bet), challenge
  (a limitation or counter-evidence), open (a new direction whose value for the line its own results
  leave unsettled). A role says what the paper does to this line's bet, so one paper can have
  different roles in different lines. Being recent, a preprint, unreplicated or scored only by
  automatic judges does not decide the role: the note says "(preprint)". A paper that changes how the
  line's bet is carried out and reports a gain from it is an improvement, also as a preprint."""

SURVEY_RULE = """A survey or position paper with no experiments of its own joins only the arc of the line
   whose area it reviews as its main subject. For any other line it discusses, or names as a possible
   direction, `leave-out` is right. Its tags name the techniques that are its main subject. The
   techniques it reviews may differ from a concept's definition in details, such as working on pixels
   where the definition says latents: that alone is no reason to drop the tag."""

PROPOSAL_SCHEMA_BASE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["placements", "axes", "suggestions", "reason"],
    "properties": {
        "placements": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["line", "action", "role", "note", "reason"],
            "properties": {
                "line": {"type": "string"},
                "action": {"type": "string", "enum": ["add", "leave-out"]},
                "role": {"type": "string", "enum": ROLES},
                "note": {"type": "string"},
                "reason": {"type": "string"},
            }}},
        "axes": {"type": "object", "additionalProperties": False,
                 "required": AXIS_KEYS,
                 "properties": {k: {"type": "array", "items": {"type": "string"}} for k in AXIS_KEYS}},
        "suggestions": {"type": "string"},
        "reason": {"type": "string"},
    },
}


def proposal_schema(line_ids: list[str], concept_ids: list[str]) -> dict:
    s = json.loads(json.dumps(PROPOSAL_SCHEMA_BASE))
    s["properties"]["placements"]["items"]["properties"]["line"]["enum"] = line_ids
    for k in AXIS_KEYS:
        s["properties"]["axes"]["properties"][k]["items"]["enum"] = concept_ids
    return s


SYSTEM = """You are the editor who keeps the Generative Vision Atlas organized. Students and
researchers learn from the atlas, so its structure must be one a newcomer can follow and every
sentence must be true.

How the atlas is organized:
- A research line is one shared design bet. Its `arc` tells the line's story, paper by paper,
  each with a role. """ + ROLE_RULE + """
- A concept is one technique or design option on one design axis. A paper's `axes` maps each axis
  to the concepts the paper uses or introduces as a central part of its method. Do not tag
  generic infrastructure every model uses unless the paper is about it.

Your task, for one paper that is already published with a checked entry:
1. For each research line the paper declares, and any other line it plainly contributes to,
   decide `add` (it joins the arc) or `leave-out` (it only uses the line's bet, or it is a pointer
   such as out-of-scope video work, or the line belongs to another domain). Apply the "uses versus
   contributes" test: a paper joins a line's arc only if it makes, extends, tests or argues
   against that line's bet.
   """ + SURVEY_RULE + """
2. For `add`, give the role and a note: one sentence, at most about 35 words, in the style of the
   line's existing notes, stating what this paper adds to that line's story. Every fact in the note
   must come from the paper's entry; copy numbers with their setting; mark preprints that are new
   and unreplicated with "(preprint)" as the existing notes do. No "first", "only",
   "state of the art" or unmatched comparisons.
3. Set `axes` to the concepts from the list that the paper uses centrally or introduces. Empty
   arrays are fine. Keep any existing tags that are still right.
   """ + EVALUATION_RULE + """
4. `suggestions`: anything a person should consider that you must not do yourself, such as a new
   concept this paper introduces that the list lacks, a new line, a wrong declared line, or a line
   whose status or one-line definition the paper makes stale. Empty if none.
5. `reason`: a short justification of the whole proposal.
Work only from the text you are given."""


def line_story(state: dict, pid: str, lid: str) -> str:
    """One line's core bet and arc, and whether this paper is already in it."""
    l = state["lines"].get(lid) or {}
    steps = "\n".join(f"    {s['role']:11} {s['paper']} ({(state['papers'].get(s['paper']) or {}).get('date', '?')}): {s['note']}"
                      for s in l.get("arc") or [])
    here = [s["role"] for s in l.get("arc") or [] if s["paper"] == pid]
    status = (f"ALREADY IN THIS ARC as {here[0]}: do not propose it again; leave it out of `placements`."
              if here else "not yet in this arc")
    return f"## {lid}: {l.get('name')}\nthis paper: {status}\ncore bet: {l.get('core_bet', '')}\narc:\n{steps}"


def other_stories(state: dict, pid: str, proposal: dict) -> str:
    """The stories of the lines a proposal names beyond the declared ones, so that the reviewer,
    the revision and the final approval can judge the role and the note against them."""
    declared = state["papers"][pid].get("lines") or []
    named = dict.fromkeys(pl["line"] for pl in proposal["placements"] if pl["line"] not in declared)
    if not named:
        return ""
    return ("\n\n<other_lines_in_the_proposal>\n"
            + "\n\n".join(line_story(state, pid, lid) for lid in named)
            + "\n</other_lines_in_the_proposal>")


def context(state: dict, pid: str) -> str:
    p = state["papers"][pid]
    entry = {k: p.get(k) for k in ("id", "title", "short", "date", "venue", "tier", "sections",
                                   "lines", "axes", "summary", "explained")}
    declared = p.get("lines") or []
    line_list = "\n".join(f"- {lid} [{l.get('primary_axis')}; {l.get('status')}]: {l.get('name')}. "
                          f"{l.get('one_line', '')}" for lid, l in state["lines"].items())
    arcs = [line_story(state, pid, lid) for lid in declared]
    concepts = "\n".join(f"- {cid} [{c.get('axis')}]: {c.get('one_line', '')}"
                         for cid, c in state["concepts"].items())
    return (f"<paper_entry>\n{yaml.safe_dump(entry, sort_keys=False, allow_unicode=True, width=100)}</paper_entry>\n\n"
            f"<declared_lines>\n" + "\n\n".join(arcs) + "\n</declared_lines>\n\n"
            f"<all_lines>\n{line_list}\n</all_lines>\n\n<concepts>\n{concepts}\n</concepts>")


REVIEW_INSTRUCTIONS = """You are the independent reviewer for a research atlas that students and researchers
learn from. Another model proposed how to place one published paper into the atlas's
structure: which research lines' arcs it joins (role and one-sentence note) and which concepts it
is tagged with. Find what is wrong; do not praise.

Check:
1. Every fact in every note is supported by the paper entry given (numbers with their setting;
   no "first", "only", "state of the art", or unmatched comparisons; preprints marked).
2. Each `add` passes the "uses versus contributes" test against the line's core bet; each
   `leave-out` is justified. The role fits the paper's relation to the line's existing story.
   """ + ROLE_RULE + """
   """ + SURVEY_RULE + """
3. Concept tags are central to the paper's method, not generic infrastructure.
   """ + EVALUATION_RULE + """
Only `placements` and `axes` are published. `suggestions` and `reason` are working notes for a
person: put remarks about their wording in `notes`, not in `issues`, unless they show that a
placement or a tag is wrong; then name that placement or tag in `field`.
Verdict `approve` only if nothing that is published is wrong. `revise` with concrete issues otherwise. For each
issue, quote what the entry actually says in `paper_says`. Use `notes` for anything the final
approver should weigh."""


def _claude(prompt: str, stdin: str, schema: dict) -> dict:
    from .llm_cli import claude_json
    return claude_json(SYSTEM, stdin, prompt + " Everything you need is on stdin.", schema, model=MODEL)


def propose(stdin: str, schema: dict) -> dict:
    return _claude("Propose the placement for this paper.", stdin, schema)


def revise(stdin: str, schema: dict, proposal: dict, review: dict) -> dict:
    return _claude(
        "An independent reviewer checked your proposal. Where the reviewer is right, fix it; where the "
        "entry supports your original choice, keep it and say why in `reason`. Return the full proposal.\n\n"
        f"<proposal>\n{json.dumps(proposal, indent=2, ensure_ascii=False)}\n</proposal>\n\n"
        f"<review>\n{json.dumps(review, indent=2, ensure_ascii=False)}\n</review>", stdin, schema)


FINAL_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["decision", "reason"],
    "properties": {"decision": {"type": "string", "enum": ["approve", "hold"]},
                   "reason": {"type": "string"}},
}


def final(stdin: str, proposal: dict, review: dict) -> dict:
    return _claude(
        "Final approval. The independent reviewer has no open issue with what the proposal below would "
        "publish, and left these notes. "
        "You cannot edit it now. `approve` only if every note is supported by the entry and none of "
        "the reviewer's notes or open issues points to a real problem in `placements` or `axes`, the "
        "only parts that are published; otherwise `hold` and say exactly what. Wording problems in "
        "`suggestions` or `reason` are not grounds to hold: a person reads those later.\n\n"
        f"<proposal>\n{json.dumps(proposal, indent=2, ensure_ascii=False)}\n</proposal>\n\n"
        f"<review>\n{json.dumps(review, indent=2, ensure_ascii=False)}\n</review>", stdin, FINAL_SCHEMA)


def unpublished_only(rev: dict) -> bool:
    """True when every open issue is about `suggestions` or `reason`, the proposal's working notes,
    which never reach the site. Anything unclear counts as published."""
    def note(field: str) -> bool:
        parts = re.split(r"[,;/&]|\band\b", re.sub(r"\([^)]*\)", "", field))
        return all(re.match(r"(suggestions?|reason)\b", p.strip()) for p in parts)
    issues = rev.get("issues") or []
    return bool(issues) and all(note(str(i.get("field") or "")) for i in issues)


def review(stdin: str, proposal: dict, rnd: int, previous: dict | None = None) -> dict:
    from .review_gpt import previous_block, second_opinion
    payload = (f"{stdin}\n\nReview round {rnd}. The proposal:\n"
               f"<proposal>\n{json.dumps(proposal, indent=2, ensure_ascii=False)}\n</proposal>"
               f"{previous_block(previous)}")
    return second_opinion(REVIEW_INSTRUCTIONS, payload)


# --------------------------------------------------------------------------- applying

def _arc_insert_at(arc: list[dict], role: str, when: str, papers: dict) -> int:
    """Index to insert a new step: after the last step of the same role not newer than it, else
    after the last step of that role, else after the last step of an earlier role."""
    same = [i for i, s in enumerate(arc) if s["role"] == role]
    if same:
        older = [i for i in same if str((papers.get(arc[i]["paper"]) or {}).get("date") or "") <= when]
        return (older[-1] if older else same[0] - 1) + 1
    earlier = [i for i, s in enumerate(arc) if ROLES.index(s["role"]) < ROLES.index(role)]
    return (earlier[-1] + 1) if earlier else 0


def add_to_arc(text: str, pid: str, role: str, note: str, papers: dict, when: str) -> str:
    """Insert one arc step into a line file's text, keeping the rest of the file byte-identical."""
    d = yaml.safe_load(text)
    arc = d.get("arc") or []
    if pid in [s["paper"] for s in arc]:
        return text
    entry = yaml.safe_dump([{"paper": pid, "role": role, "note": note}], sort_keys=False,
                           allow_unicode=True, width=100)
    m = re.search(r"^arc:[ \t]*(\[\])?\n", text, re.M)
    if not m:
        return text.rstrip("\n") + "\narc:\n" + entry
    if m.group(1):  # "arc: []"
        return text[:m.start()] + "arc:\n" + entry + text[m.end():]
    starts = [mm.start() for mm in re.finditer(r"^- paper: ", text[m.end():], re.M)]
    starts = [m.end() + s for s in starts][:len(arc)]
    k = _arc_insert_at(arc, role, when, papers)
    if k < len(arc):
        pos = starts[k]
    else:  # after the last step: the end of the arc block (next top-level key or EOF)
        nxt = re.search(r"^[A-Za-z_]", text[starts[-1] + 1:], re.M)
        pos = starts[-1] + 1 + nxt.start() if nxt else len(text)
        if not text[:pos].endswith("\n"):
            entry = "\n" + entry
    return text[:pos] + entry + text[pos:]


def set_top_level(text: str, key: str, value, before: str = "links") -> str:
    """Replace a top-level YAML key's block, or insert it before `before` (or at the end)."""
    block = yaml.safe_dump({key: value}, sort_keys=False, allow_unicode=True, width=100)
    pat = re.compile(rf"^{re.escape(key)}:.*\n(?:(?:[ -].*)?\n)*?(?=^[A-Za-z_]|\Z)", re.M)
    if pat.search(text):
        return pat.sub(lambda _: block, text, count=1)
    m = re.search(rf"^{re.escape(before)}:", text, re.M)
    return text[:m.start()] + block + text[m.start():] if m else text.rstrip("\n") + "\n" + block



def merged_axes(paper: dict, proposal: dict) -> dict:
    """The proposal's axes, keeping the paper's existing metric tags (`evaluation`) when the
    proposal names none: those come from a separate pass, and the organizer is not asked about them."""
    axes = {k: v for k, v in proposal["axes"].items() if v}
    old_eval = (paper.get("axes") or {}).get("evaluation")
    if axes and old_eval and not axes.get("evaluation"):
        axes["evaluation"] = old_eval
    return axes

def apply(state: dict, pid: str, proposal: dict) -> list[Path]:
    """Write the approved change; returns the files touched (for revert)."""
    paper = state["papers"][pid]
    when = str(paper.get("date") or "")
    touched: dict[Path, str] = {}
    lines = list(paper.get("lines") or [])
    for pl in proposal["placements"]:
        if pl["action"] != "add":
            continue
        f = config.DATA / "lines" / f"{pl['line']}.yaml"
        old = touched.get(f) or f.read_text()
        touched[f] = add_to_arc(old, pid, pl["role"], pl["note"].strip(), state["papers"], when)
        if pl["line"] not in lines:
            lines.append(pl["line"])
    pf = config.DATA / "papers" / f"{pid}.yaml"
    ptext = pf.read_text()
    axes = merged_axes(paper, proposal)
    if axes and axes != (paper.get("axes") or {}):
        ptext = set_top_level(ptext, "axes", axes, before="lines")
    if lines != list(paper.get("lines") or []):
        ptext = set_top_level(ptext, "lines", sorted(lines), before="links")
    if ptext != pf.read_text():
        touched[pf] = ptext
    originals = {f: f.read_text() for f in touched}
    for f, t in touched.items():
        f.write_text(t)
    return list(originals.items())


def validates() -> tuple[bool, str]:
    import subprocess
    import sys
    r = subprocess.run([sys.executable, str(config.ROOT / "scripts" / "validate.py")],
                       capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr)[-800:]


# --------------------------------------------------------------------------- one paper

def organize_one(state: dict, pid: str, dry_run: bool = False) -> dict:
    schema = proposal_schema(list(state["lines"]), list(state["concepts"]))
    stdin = context(state, pid)
    log = {"paper": pid, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "model": MODEL, "needs": needs(state["papers"][pid], state["lines"]), "rounds": []}
    prev = LOG_DIR / f"{pid}.json"
    if prev.exists():  # a retry of a held decision: the earlier review is context for the proposer
        old = json.loads(prev.read_text())
        log["retried"] = True
        stdin += (f"\n\n<earlier_attempt>\nAn earlier attempt was held: {old.get('reason', '')}\n"
                  f"Its last proposal and review:\n{json.dumps(old.get('rounds', [])[-2:], ensure_ascii=False)[:6000]}"
                  "\n</earlier_attempt>")
    prop = propose(stdin, schema)
    log["rounds"].append({"step": "claude-propose", "output": prop})
    outcome, reason = "held", "reviewers did not agree within the round limit"
    rev = None
    for rnd in range(1, REVIEW_ROUNDS + 1):
        full = stdin + other_stories(state, pid, prop)
        rev = review(full, prop, rnd, rev)
        log["rounds"].append({"step": f"review-{rnd}", "output": rev})
        open_notes = rnd == REVIEW_ROUNDS and rev["verdict"] != "approve" and unpublished_only(rev)
        if rev["verdict"] == "approve" or open_notes:
            fin = final(full, prop, rev)
            log["rounds"].append({"step": "claude-final", "output": fin})
            outcome, reason = ("approved", fin["reason"]) if fin["decision"] == "approve" \
                else ("held", f"Claude final: {fin['reason']}")
            break
        if rnd < REVIEW_ROUNDS:
            prop = revise(full, schema, prop, rev)
            log["rounds"].append({"step": f"claude-revise-{rnd}", "output": prop})
        else:
            reason = "still disputed: " + "; ".join(i["problem"] for i in rev["issues"][:3])
    log["suggestions"] = prop.get("suggestions", "")
    if open_notes:   # the person who reads the suggestions also sees what the reviewer questioned
        log["suggestions"] += "\nReviewer's open points: " + "; ".join(i["problem"] for i in rev["issues"])
    if outcome == "approved":
        adds = [p for p in prop["placements"] if p["action"] == "add"]
        axes = merged_axes(state["papers"][pid], prop)
        if not adds and (not axes or axes == (state["papers"][pid].get("axes") or {})):
            outcome = "no-change"
        elif dry_run:
            outcome = "applied (dry run)"
        else:
            originals = apply(state, pid, prop)
            ok, out = validates()
            if ok:
                outcome = "applied"
                log["files"] = [str(f.relative_to(config.DATA.parent)) for f, _ in originals]
            else:
                for f, t in originals:
                    f.write_text(t)
                outcome, reason = "held", "change failed validation: " + out[-500:]
    log.update(outcome=outcome, reason=reason)
    if not dry_run:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        (LOG_DIR / f"{pid}.json").write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n")
    return log


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=MAX_PER_DAY)
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    from .llm_cli import UsageLimit, available
    if available():
        print("Organizing skipped: claude not installed.")
        return 0
    state = atlas()
    todo = candidates(state, args.only)
    print(f"Organize: {len(todo)} papers need placement or concept tags; doing {min(len(todo), args.max)}.")
    for pid in todo[:args.max]:
        print(f"\n== {pid}")
        try:
            log = organize_one(state, pid, args.dry_run)
        except UsageLimit as e:
            print(f"   stopped: usage limit reached; the rest wait for the next run. {str(e)[:160]}")
            break
        except Exception as e:  # noqa: BLE001 - one paper must not stop the run
            print(f"   error: {type(e).__name__}: {str(e)[:200]}")
            continue
        print(f"   {log['outcome']}: {log['reason'][:200]}")
        if log.get("suggestions"):
            print(f"   suggestion: {log['suggestions'][:300]}")
        state = atlas()  # the next paper sees this one's placement
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
