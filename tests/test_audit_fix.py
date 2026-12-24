"""Offline tests for the audit fix step: models stubbed, real entries never written."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("audit_fix", ROOT / "scripts" / "audit_fix.py")
af = importlib.util.module_from_spec(spec)
spec.loader.exec_module(af)

P = {"id": "x-2026", "arxiv": "2699.00001", "summary": "s",
     "explained": {f: "t" for f in af.curate.EXPLAINED_FIELDS}}
REV = {"summary": "s2", "explained": {f: "t2" for f in af.curate.EXPLAINED_FIELDS}, "changes": []}


@pytest.fixture
def stubs(tmp_path, monkeypatch):
    monkeypatch.setattr(af, "OUT", tmp_path)
    (tmp_path / "x-2026.correctness.json").write_text(
        '{"verdict": "fix", "findings": [{"field": "evidence", "problem": "p", "suggestion": "q"}]}')
    monkeypatch.setattr(af.sources, "fetch", lambda a, b: af.sources.Source("text", "full-text", "stub"))
    monkeypatch.setattr(af, "revise", lambda *a: dict(REV))
    written = []
    monkeypatch.setattr(af, "write_entry", lambda pid, e: written.append(pid))
    return written


def finding(sev):
    return {"field": "f", "problem": "p", "suggestion": "s", "severity": sev}


def test_nuances_only_is_written(stubs, monkeypatch):
    monkeypatch.setattr(af, "check", lambda *a: {"verdict": "fix", "findings": [finding("nuance")] * 3, "notes": ""})
    log = af.fix_one(P, "")
    assert log["outcome"] == "written" and stubs == ["x-2026"] and len(log["rounds"]) == 1


def test_error_left_after_two_rounds_is_not_written(stubs, monkeypatch):
    monkeypatch.setattr(af, "check", lambda *a: {"verdict": "fix", "findings": [finding("error")], "notes": ""})
    log = af.fix_one(P, "")
    assert log["outcome"] == "needs-opus" and stubs == [] and len(log["rounds"]) == 2
