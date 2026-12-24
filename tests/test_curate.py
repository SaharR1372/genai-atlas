"""
Offline tests for automatic curation. Both models and the source fetch are replaced with
stubs, so these check the control flow and the written entry, not model quality.
"""
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import config, curate, judges, review_gpt, sources  # noqa: E402

PASS = {"verdict": "pass", "findings": [], "notes": ""}

DRAFT = {
    "decision": "include", "reason": "", "short": "TestGen", "tier": "emerging",
    "sections": ["generation"], "lines": ["line-flow-matching"], "orgs": [],
    "summary": "A test entry.",
    "explained": {f: f"Test {f}." for f in curate.EXPLAINED_FIELDS},
}


@pytest.fixture
def queue_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CANDIDATES", tmp_path / "candidates")
    monkeypatch.setattr(curate, "LOG_DIR", tmp_path / "curation")
    config.CANDIDATES.mkdir()
    cand = {"id": "testgen-269999999", "title": "TestGen: A Test", "arxiv": "2699.99999",
            "date": "2026-12", "authors": ["A. Author"], "summary": "abstract",
            "_review": {"score": 9.0}}
    path = config.CANDIDATES / "testgen-269999999.yaml"
    path.write_text(yaml.safe_dump(cand, sort_keys=False))
    monkeypatch.setattr(sources, "fetch",
                        lambda a, b: sources.Source("full text " * 1000, "full-text", "stub"))
    monkeypatch.setattr(curate, "claude_final",
                        lambda *a: {"decision": "approve", "reason": "all claims supported"})
    monkeypatch.setattr(judges, "run_all", lambda *a: {n: dict(PASS) for n in judges.NAMES})
    yield path, cand
    for f in (config.DATA / "papers").glob("testgen-2026*.yaml"):
        f.unlink()


def run(path, cand):
    lines = curate.load_lines()
    return curate.curate_one(path, cand, lines, curate.draft_schema([l["id"] for l in lines]),
                             "sys", dry_run=False)


def test_both_approve_publishes_a_valid_entry(queue_dir, monkeypatch):
    path, cand = queue_dir
    monkeypatch.setattr(curate, "claude_draft", lambda *a: dict(DRAFT))
    monkeypatch.setattr(review_gpt, "review",
                        lambda *a: {"verdict": "approve", "in_scope": True, "issues": [], "notes": ""})
    log = run(path, cand)
    assert log["outcome"] == "published", log["reason"]
    entry = yaml.safe_load((config.DATA / "papers" / f"{log['paper_id']}.yaml").read_text())
    assert entry["status"]["verified"] and entry["explained"]["depth"] == "full-text"
    assert entry["tier"] == "emerging" and not path.exists()


def test_revision_round_then_approval(queue_dir, monkeypatch):
    path, cand = queue_dir
    verdicts = iter(["revise", "approve"])
    revised = []
    monkeypatch.setattr(curate, "claude_draft", lambda *a: dict(DRAFT))
    monkeypatch.setattr(curate, "claude_revise", lambda *a: revised.append(1) or dict(DRAFT))
    monkeypatch.setattr(review_gpt, "review", lambda *a: {
        "verdict": next(verdicts), "in_scope": True,
        "issues": [{"field": "evidence", "problem": "wrong number", "paper_says": "0.88"}], "notes": ""})
    log = run(path, cand)
    assert revised and log["outcome"] == "published"
    steps = [r["step"] for r in log["rounds"]]
    assert steps == ["claude-draft", "judge-correctness", "judge-clarity", "judge-placement",
                     "gpt-review-1", "claude-revise-1", "gpt-review-2", "claude-final"]


def test_claude_final_hold_blocks_publishing(queue_dir, monkeypatch):
    path, cand = queue_dir
    monkeypatch.setattr(curate, "claude_draft", lambda *a: dict(DRAFT))
    monkeypatch.setattr(review_gpt, "review", lambda *a: {
        "verdict": "approve", "in_scope": True, "issues": [], "notes": "FID is on a different split"})
    monkeypatch.setattr(curate, "claude_final",
                        lambda *a: {"decision": "hold", "reason": "GPT's FID note is right"})
    log = run(path, cand)
    assert log["outcome"] == "held" and "FID" in log["reason"]
    assert yaml.safe_load(path.read_text())["_review"]["curation"]["status"] == "held"
    assert not list((config.DATA / "papers").glob("testgen-2026*.yaml"))


def test_daily_budget_caps_attempts(queue_dir, monkeypatch, capsys):
    path, cand = queue_dir
    attempted = []
    monkeypatch.setattr(curate, "curate_one", lambda p, *a: attempted.append(p) or
                        {"outcome": "held", "reason": "x", "depth": "full-text"})
    monkeypatch.setattr(curate, "MAX_PER_DAY", 2)
    for i in range(3):  # 4 candidates in the queue
        (config.CANDIDATES / f"extra-{i}.yaml").write_text(yaml.safe_dump(
            {"title": f"Extra {i}", "arxiv": f"2699.0000{i}", "_review": {"score": 1.0}}))
    monkeypatch.setattr(sys, "argv", ["curate"])
    import shutil
    monkeypatch.setattr(shutil, "which", lambda name: "/bin/" + name)
    curate.main()
    assert len(attempted) == 2
    curate.main()  # a second run the same day does nothing
    assert len(attempted) == 2 and "curating 0 now" in capsys.readouterr().out


def test_unresolved_dispute_is_held_not_published(queue_dir, monkeypatch):
    path, cand = queue_dir
    monkeypatch.setattr(curate, "claude_draft", lambda *a: dict(DRAFT))
    monkeypatch.setattr(curate, "claude_revise", lambda *a: dict(DRAFT))
    monkeypatch.setattr(review_gpt, "review", lambda *a: {
        "verdict": "revise", "in_scope": True,
        "issues": [{"field": "method", "problem": "unsupported", "paper_says": "-"}], "notes": ""})
    log = run(path, cand)
    assert log["outcome"] == "held"
    held = yaml.safe_load(path.read_text())
    assert held["_review"]["curation"]["status"] == "held"
    assert not list((config.DATA / "papers").glob("testgen-2026*.yaml"))


def test_gpt_reject_removes_candidate(queue_dir, monkeypatch):
    path, cand = queue_dir
    monkeypatch.setattr(curate, "claude_draft", lambda *a: dict(DRAFT))
    monkeypatch.setattr(review_gpt, "review",
                        lambda *a: {"verdict": "reject", "in_scope": False, "issues": [], "notes": "video"})
    log = run(path, cand)
    assert log["outcome"] == "rejected" and not path.exists()


def test_missing_cli_tools_means_no_op(monkeypatch, capsys):
    import shutil
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(sys, "argv", ["curate"])
    assert curate.main() == 0
    assert "skipped" in capsys.readouterr().out


def test_judge_findings_trigger_one_revision_before_gpt(queue_dir, monkeypatch):
    path, cand = queue_dir
    order, seen = [], {}
    monkeypatch.setattr(curate, "claude_draft", lambda *a: dict(DRAFT))
    monkeypatch.setattr(judges, "run_all", lambda *a: {
        "correctness": dict(PASS),
        "clarity": {"verdict": "fix", "notes": "",
                    "findings": [{"field": "idea", "problem": "needs the method", "suggestion": "say X"}]},
        "placement": dict(PASS)})

    def revise(system, block, schema, draft, review, by=""):
        order.append("revise")
        seen.update(review=review, by=by)
        return dict(DRAFT)
    monkeypatch.setattr(curate, "claude_revise", revise)
    monkeypatch.setattr(review_gpt, "review", lambda *a: order.append("gpt") or
                        {"verdict": "approve", "in_scope": True, "issues": [], "notes": ""})
    log = run(path, cand)
    assert order == ["revise", "gpt"] and log["outcome"] == "published"
    assert "judges" in seen["by"] and seen["review"]["issues"][0]["problem"].startswith("[clarity]")


def test_judges_skipped_when_claude_rejects(queue_dir, monkeypatch):
    path, cand = queue_dir
    monkeypatch.setattr(curate, "claude_draft", lambda *a: dict(DRAFT, decision="reject", reason="video"))
    monkeypatch.setattr(judges, "run_all", lambda *a: pytest.fail("judges should not run"))
    assert run(path, cand)["outcome"] == "rejected"


def test_placement_context_lists_line_papers():
    lines = curate.load_lines()
    ctx = judges.line_context({"lines": ["line-flow-matching"]}, lines)
    assert "Core bet:" in ctx and "line-flow-matching" in ctx and "SD3" in ctx
    assert all(judges.prompt(n) for n in judges.NAMES)
    assert "decision" not in judges._entry_only(DRAFT)


@pytest.fixture
def published(monkeypatch):
    """A temporary published paper to re-curate; removed afterwards."""
    f = config.DATA / "papers" / "testgen-2026.yaml"
    src = yaml.safe_load((config.DATA / "papers" / "welm-image-2026.yaml").read_text())
    src.update(id="testgen-2026", short="TestGen", lines=["line-flow-matching"])
    f.write_text(yaml.safe_dump(src, sort_keys=False, allow_unicode=True, width=100))
    before = f.read_text()
    yield f, before
    f.unlink(missing_ok=True)


def test_requeue_replaces_in_place_when_approved(queue_dir, published, monkeypatch):
    f, before = published
    stem = curate.requeue("testgen-2026")
    path = config.CANDIDATES / f"{stem}.yaml"
    cand = yaml.safe_load(path.read_text())
    assert cand["_review"]["replaces"] == "testgen-2026"
    monkeypatch.setattr(curate, "claude_draft", lambda *a: dict(DRAFT, lines=[]))
    monkeypatch.setattr(review_gpt, "review",
                        lambda *a: {"verdict": "approve", "in_scope": True, "issues": [], "notes": ""})
    log = run(path, cand)
    assert log["outcome"] == "published" and log["paper_id"] == "testgen-2026"
    assert yaml.safe_load(f.read_text())["lines"] == []
    assert not list((config.DATA / "papers").glob("testgen-2026-*.yaml"))


def test_requeue_keeps_old_entry_when_new_one_fails(queue_dir, published, monkeypatch):
    f, before = published
    stem = curate.requeue("testgen-2026")
    path = config.CANDIDATES / f"{stem}.yaml"
    monkeypatch.setattr(curate, "claude_draft", lambda *a: dict(DRAFT))
    monkeypatch.setattr(review_gpt, "review",
                        lambda *a: {"verdict": "approve", "in_scope": True, "issues": [], "notes": ""})
    monkeypatch.setattr(curate, "validates", lambda: (False, "boom"))
    log = run(path, yaml.safe_load(path.read_text()))
    assert log["outcome"] == "held" and f.read_text() == before


def test_usage_limit_stops_without_penalty(queue_dir, monkeypatch, capsys):
    path, cand = queue_dir
    from pipeline.llm_cli import UsageLimit, _fail
    assert isinstance(_fail("You've hit your 5-hour limit"), UsageLimit)
    assert not isinstance(_fail("schema mismatch"), UsageLimit)
    calls = []

    def limited(*a):
        calls.append(1)
        raise UsageLimit("You've hit your 5-hour limit")
    monkeypatch.setattr(curate, "curate_one", limited)
    (config.CANDIDATES / "extra.yaml").write_text(yaml.safe_dump(
        {"title": "Extra", "arxiv": "2699.00001", "_review": {"score": 1.0}}))
    import shutil
    monkeypatch.setattr(shutil, "which", lambda name: "/bin/" + name)
    monkeypatch.setattr(sys, "argv", ["curate"])
    curate.main()
    assert len(calls) == 1 and curate.attempted_today() == 0
    assert "curation" not in (yaml.safe_load(path.read_text())["_review"])
    assert "usage limit" in capsys.readouterr().out


def test_requeued_candidate_has_paper_shape(queue_dir):
    stem = curate.requeue("welm-image-2026")
    c = yaml.safe_load((config.CANDIDATES / f"{stem}.yaml").read_text())
    assert c["status"]["verified"] is False and "explained" not in c and c["type"] == "paper"


def test_already_published_candidate_is_dropped_from_queue(queue_dir, monkeypatch):
    path, _ = queue_dir
    stale = config.CANDIDATES / "stale.yaml"
    stale.write_text(yaml.safe_dump({"id": "stale", "title": "Old", "arxiv": "2699.88888",
                                     "_review": {"score": 99}}))
    monkeypatch.setattr(curate, "known_arxiv", lambda: {"2699.88888"})
    items = curate.queue()
    assert [t[1] for t in items] == [path] and not stale.exists()


def test_requeued_candidate_stays_in_queue_although_published(queue_dir, monkeypatch):
    path, _ = queue_dir
    rq = config.CANDIDATES / "recurate-x.yaml"
    rq.write_text(yaml.safe_dump({"id": "recurate-x", "title": "X", "arxiv": "2699.88888",
                                  "_review": {"score": 0, "replaces": "x-2026"}}))
    monkeypatch.setattr(curate, "known_arxiv", lambda: {"2699.88888"})
    assert rq in [t[1] for t in curate.queue()]


def test_foundational_flag_adds_editor_note_to_every_model_input():
    from pipeline import curate, sources
    src = sources.Source(text="body", depth="full-text", origin="https://arxiv.org/html/2006.11239")
    meta = {"title": "DDPM", "arxiv": "2006.11239", "authors": ["A"], "foundational": True}
    assert curate.FOUNDATIONAL_NOTE in curate._paper_block(meta, src)["text"]
    meta["foundational"] = False
    assert curate.FOUNDATIONAL_NOTE not in curate._paper_block(meta, src)["text"]
