"""Offline tests for the phase 5 text audit: models stubbed, files in a temp dir."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("audit_text", ROOT / "scripts" / "audit_text.py")
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)


@pytest.fixture
def doc(tmp_path, monkeypatch):
    monkeypatch.setattr(at, "ROOT", tmp_path)
    monkeypatch.setattr(at, "OUT", tmp_path / "out")
    (tmp_path / "out").mkdir()
    y = tmp_path / "x.yaml"
    y.write_text("id: x\ncore_bet: DiT reaches FID 2.0 first.\n")
    d = {"id": "line-x", "kind": "line", "files": [y]}
    (tmp_path / "out" / "line-x.check.json").write_text(json.dumps({"verdict": "fix", "findings": [
        {"file": "x.yaml", "quote": "FID 2.0", "check": 2, "problem": "p", "severity": "error", "suggestion": "s"}]}))
    monkeypatch.setattr(at, "stdin_for", lambda d: "stdin")
    monkeypatch.setattr(at, "full_texts", lambda f: "")
    return d, y


def edit(old, new, action="fixed"):
    return {"file": "x.yaml", "old": old, "new": new, "finding": "f", "action": action}


def test_edit_applies_once_and_yaml_must_parse(doc):
    d, y = doc
    texts, bad = at.apply_edits(d, [edit("FID 2.0", "FID 2.27"), edit("missing", "x")])
    assert "FID 2.27" in texts["x.yaml"] and len(bad) == 1
    texts, bad = at.apply_edits(d, [edit("core_bet: DiT", "core_bet: [DiT")])
    assert any("error" in b for b in bad)


def test_fix_written_when_recheck_clean(doc, monkeypatch):
    d, y = doc
    monkeypatch.setattr(at, "claude_json", lambda *a, **k: {"edits": [edit("FID 2.0", "FID 2.27")]})
    monkeypatch.setattr(at, "check", lambda *a, **k: {"verdict": "pass", "findings": []})
    log = at.fix(d)
    assert log["outcome"] == "written" and "2.27" in y.read_text()


def test_fix_restores_files_when_errors_remain(doc, monkeypatch):
    d, y = doc
    before = y.read_text()
    monkeypatch.setattr(at, "claude_json", lambda *a, **k: {"edits": [edit("FID 2.0", "FID 9")]})
    err = {"file": "x.yaml", "quote": "q", "check": 1, "problem": "p", "severity": "error", "suggestion": "s"}
    monkeypatch.setattr(at, "check", lambda *a, **k: {"verdict": "fix", "findings": [err]})
    log = at.fix(d)
    assert log["outcome"] == "needs-opus" and y.read_text() == before
