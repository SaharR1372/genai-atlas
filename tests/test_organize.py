"""
Offline tests for the organizer and the held-paper retry. Every model call is a stub;
the atlas data is a temporary copy, so the real repo is never written.
"""
import shutil
import sys
from datetime import date
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import config, curate, organize  # noqa: E402

LINE = """id: line-test
type: line
name: Test line
primary_axis: objective
one_line: A test bet.
status: emerging
since: 2024-01
arc:
- paper: old-2024
  role: origin
  note: The origin.
- paper: mid-2025
  role: improvement
  note: An improvement.
- paper: late-2026
  role: challenge
  note: A limitation.
competes_with: []
"""

PAPER = """id: new-2025
type: paper
title: New Paper
short: New
date: 2025-06
tier: emerging
sections:
- generation
lines:
- line-test
links:
  code: null
summary: A new paper.
"""


@pytest.fixture
def data(tmp_path, monkeypatch):
    d = tmp_path / "data"
    for sub in ("lines", "papers", "concepts"):
        (d / sub).mkdir(parents=True)
    (d / "lines" / "line-test.yaml").write_text(LINE)
    (d / "papers" / "new-2025.yaml").write_text(PAPER)
    for pid, when in (("old-2024", "2024-01"), ("mid-2025", "2025-01"), ("late-2026", "2026-01")):
        (d / "papers" / f"{pid}.yaml").write_text(
            f"id: {pid}\ntype: paper\ntitle: T\ndate: {when}\nlines:\n- line-test\naxes:\n  objective:\n  - fm\n")
    (d / "concepts" / "fm.yaml").write_text("id: fm\ntype: concept\nname: FM\naxis: objective\none_line: x\n")
    monkeypatch.setattr(config, "DATA", d)
    monkeypatch.setattr(organize, "LOG_DIR", d / "monitor" / "organize")
    monkeypatch.setattr(organize, "validates", lambda: (True, ""))
    return d


def proposal(action="add", role="improvement"):
    axes = {k: [] for k in organize.AXIS_KEYS}
    axes["objective"] = ["fm"]
    return {"placements": [{"line": "line-test", "action": action, "role": role,
                            "note": "Adds a test idea (preprint).", "reason": "contributes"}],
            "axes": axes, "suggestions": "", "reason": "ok"}


def stub_chain(monkeypatch, prop, verdicts=("approve",), final="approve"):
    calls = {"review": 0}
    monkeypatch.setattr(organize, "propose", lambda *a: prop)
    monkeypatch.setattr(organize, "revise", lambda *a: prop)

    def review(*a):
        v = verdicts[min(calls["review"], len(verdicts) - 1)]
        calls["review"] += 1
        return {"verdict": v, "in_scope": True, "notes": "",
                "issues": [] if v == "approve" else [{"field": "note", "problem": "p", "paper_says": "q"}]}
    monkeypatch.setattr(organize, "review", review)
    monkeypatch.setattr(organize, "final", lambda *a: {"decision": final, "reason": "checked"})
    return calls


def test_candidates_find_unplaced_and_untagged(data):
    assert organize.candidates(organize.atlas()) == ["new-2025"]


def test_approved_placement_is_inserted_in_role_and_date_order(data, monkeypatch):
    stub_chain(monkeypatch, proposal())
    log = organize.organize_one(organize.atlas(), "new-2025")
    assert log["outcome"] == "applied", log["reason"]
    text = (data / "lines" / "line-test.yaml").read_text()
    arc = yaml.safe_load(text)["arc"]
    assert [s["paper"] for s in arc] == ["old-2024", "mid-2025", "new-2025", "late-2026"]
    assert text.startswith(LINE.split("arc:")[0]) and text.endswith("competes_with: []\n")
    paper = yaml.safe_load((data / "papers" / "new-2025.yaml").read_text())
    assert paper["axes"] == {"objective": ["fm"]} and paper["lines"] == ["line-test"]
    # logged, so it is not reconsidered tomorrow
    assert organize.candidates(organize.atlas()) == []


def test_new_role_goes_after_earlier_roles(data, monkeypatch):
    stub_chain(monkeypatch, proposal(role="scaling"))
    organize.organize_one(organize.atlas(), "new-2025")
    arc = yaml.safe_load((data / "lines" / "line-test.yaml").read_text())["arc"]
    assert [s["paper"] for s in arc] == ["old-2024", "mid-2025", "new-2025", "late-2026"]


def test_final_hold_writes_nothing(data, monkeypatch):
    stub_chain(monkeypatch, proposal(), final="hold")
    before = (data / "lines" / "line-test.yaml").read_text()
    log = organize.organize_one(organize.atlas(), "new-2025")
    assert log["outcome"] == "held"
    assert (data / "lines" / "line-test.yaml").read_text() == before


def test_unresolved_review_is_held(data, monkeypatch):
    calls = stub_chain(monkeypatch, proposal(), verdicts=("revise", "revise"))
    log = organize.organize_one(organize.atlas(), "new-2025")
    assert log["outcome"] == "held" and calls["review"] == organize.REVIEW_ROUNDS


def test_failed_validation_reverts(data, monkeypatch):
    stub_chain(monkeypatch, proposal())
    monkeypatch.setattr(organize, "validates", lambda: (False, "boom"))
    before = {f: f.read_text() for f in data.rglob("*.yaml")}
    log = organize.organize_one(organize.atlas(), "new-2025")
    assert log["outcome"] == "held" and "validation" in log["reason"]
    assert {f: f.read_text() for f in before} == before


def test_leave_out_with_no_new_tags_is_no_change(data, monkeypatch):
    p = proposal(action="leave-out")
    p["axes"]["objective"] = []
    stub_chain(monkeypatch, p)
    assert organize.organize_one(organize.atlas(), "new-2025")["outcome"] == "no-change"


def test_set_top_level_replaces_existing_block():
    text = "id: x\naxes:\n  objective:\n  - a\nlines:\n- l\n"
    out = organize.set_top_level(text, "axes", {"objective": ["b"]}, before="lines")
    assert yaml.safe_load(out) == {"id": "x", "axes": {"objective": ["b"]}, "lines": ["l"]}


def test_held_paper_is_retried_once_after_a_wait():
    today = date(2026, 12, 20)
    assert curate.retry_due({"status": "held", "reason": "overclaim", "on": "2026-12-15"}, today)
    assert not curate.retry_due({"status": "held", "reason": "overclaim", "on": "2026-12-19"}, today)
    assert not curate.retry_due({"status": "held", "reason": "x", "on": "2026-12-01", "retried": True}, today)
    assert not curate.retry_due({"status": "held", "reason": "failed twice", "on": "2026-12-01"}, today)


def test_held_decision_is_retried_once(data, monkeypatch):
    stub_chain(monkeypatch, proposal(), final="hold")
    organize.organize_one(organize.atlas(), "new-2025")
    assert organize.decided("new-2025")                       # not again the same day
    assert not organize.decided("new-2025", date(2099, 1, 1))  # due after the wait
    stub_chain(monkeypatch, proposal(), final="hold")
    log = organize.organize_one(organize.atlas(), "new-2025")
    assert log["retried"] and organize.decided("new-2025", date(2099, 1, 1))


def test_context_marks_lines_that_already_hold_the_paper(data):
    ctx = organize.context(organize.atlas(), "mid-2025")
    assert "ALREADY IN THIS ARC as improvement" in ctx


def test_add_queues_a_paper_first(tmp_path, monkeypatch):
    from pipeline import add, discover
    monkeypatch.setattr(config, "CANDIDATES", tmp_path / "cand")
    monkeypatch.setattr(add, "fetch_meta", lambda a: discover.Candidate(
        arxiv=a, title="A Test Paper Title", abstract="abs", authors=["X"], published="2026-11-02"))
    stem = add.add("2611.00001v2", foundational=True)
    doc = yaml.safe_load((config.CANDIDATES / f"{stem}.yaml").read_text())
    assert doc["arxiv"] == "2611.00001" and doc["_review"]["score"] == 99.0
    assert doc["_review"]["foundational"] is True
    with pytest.raises(SystemExit):
        add.add("2406.06525")  # LlamaGen is already published


def test_which_fields_are_unpublished():
    def rev(*fields):
        return {"issues": [{"field": f, "problem": "p"} for f in fields]}
    assert organize.unpublished_only(rev("suggestions[3].replacement_note", "suggestions (new concept)", "reason"))
    assert organize.unpublished_only(rev("suggestions and reason"))
    assert not organize.unpublished_only(rev("suggestions[0]", "axes.evaluation"))
    assert not organize.unpublished_only(rev("axes.conditioning / reason"))
    assert not organize.unpublished_only(rev("placements[0].reason"))
    assert not organize.unpublished_only(rev(""))
    assert not organize.unpublished_only(rev())


def _suggestion_issue_chain(monkeypatch, final):
    stub_chain(monkeypatch, proposal(), verdicts=("revise", "revise"), final=final)
    monkeypatch.setattr(organize, "review", lambda *a: {
        "verdict": "revise", "notes": "", "issues": [{"field": "suggestions[1]", "problem": "name the task", "paper_says": "q"}]})


def test_open_points_on_suggestions_go_to_the_final_approver(data, monkeypatch):
    _suggestion_issue_chain(monkeypatch, "approve")
    log = organize.organize_one(organize.atlas(), "new-2025")
    assert log["outcome"] == "applied" and log["rounds"][-1]["step"] == "claude-final"
    assert "Reviewer's open points: name the task" in log["suggestions"]


def test_final_approver_can_still_hold_them(data, monkeypatch):
    _suggestion_issue_chain(monkeypatch, "hold")
    assert organize.organize_one(organize.atlas(), "new-2025")["outcome"] == "held"


def test_proposer_and_reviewer_share_the_evaluation_rule():
    assert organize.EVALUATION_RULE in organize.SYSTEM
    assert organize.EVALUATION_RULE in organize.REVIEW_INSTRUCTIONS


def test_existing_metric_tags_are_kept_when_none_are_named():
    axes = {k: [] for k in organize.AXIS_KEYS}
    paper = {"axes": {"evaluation": ["fid"]}}
    assert organize.merged_axes(paper, {"axes": {**axes, "objective": ["x"]}}) == {
        "objective": ["x"], "evaluation": ["fid"]}


def test_proposer_and_reviewer_share_the_survey_rule():
    assert organize.SURVEY_RULE in organize.SYSTEM
    assert organize.SURVEY_RULE in organize.REVIEW_INSTRUCTIONS


def test_proposer_and_reviewer_share_the_role_definitions():
    assert organize.ROLE_RULE in organize.SYSTEM
    assert organize.ROLE_RULE in organize.REVIEW_INSTRUCTIONS
    assert all(f"{r} (" in " ".join(organize.ROLE_RULE.split()) for r in organize.ROLES)


def test_every_later_step_sees_the_story_of_an_undeclared_line(data, monkeypatch):
    (data / "lines" / "line-other.yaml").write_text(
        LINE.replace("line-test", "line-other").replace("The origin.", "The other origin."))
    prop = proposal()
    prop["placements"][0]["line"] = "line-other"
    stub_chain(monkeypatch, prop)
    seen = {}

    def review(stdin, prop, rnd, previous=None):
        seen[f"review-{rnd}"] = stdin
        return {"verdict": "approve" if rnd == 2 else "revise", "in_scope": True, "notes": "",
                "issues": [] if rnd == 2 else [{"field": "note", "problem": "p", "paper_says": "q"}]}
    monkeypatch.setattr(organize, "review", review)
    monkeypatch.setattr(organize, "revise", lambda stdin, *a: seen.update(revise=stdin) or prop)
    monkeypatch.setattr(organize, "final", lambda stdin, *a: seen.update(final=stdin)
                        or {"decision": "approve", "reason": "checked"})
    state = organize.atlas()
    assert "The other origin." not in organize.context(state, "new-2025")
    organize.organize_one(state, "new-2025")
    assert set(seen) == {"review-1", "revise", "review-2", "final"}
    assert all("The other origin." in text for text in seen.values())


def test_no_extra_story_for_declared_lines(data):
    assert organize.other_stories(organize.atlas(), "new-2025", proposal()) == ""
