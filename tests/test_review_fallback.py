"""The review falls back to Claude when GPT is unavailable (D032). All model calls are stubbed."""
import shutil

import pytest

from pipeline import llm_cli, review_gpt

OK = {"verdict": "approve", "in_scope": True, "issues": [], "notes": ""}


@pytest.fixture(autouse=True)
def reset(monkeypatch):
    monkeypatch.setattr(review_gpt, "_gpt_down", None)
    monkeypatch.setattr(shutil, "which", lambda name: "/bin/" + name)


def test_gpt_used_when_available(monkeypatch):
    monkeypatch.setattr(llm_cli, "codex_json", lambda *a: dict(OK))
    monkeypatch.setattr(llm_cli, "claude_json", lambda *a, **k: pytest.fail("Claude must not run"))
    assert review_gpt.review("paper", {}, 1)["model"] == "codex default"


def test_usage_limit_falls_back_to_claude_and_sticks(monkeypatch):
    calls = {"codex": 0, "claude": []}

    def codex(*a):
        calls["codex"] += 1
        raise llm_cli.UsageLimit("You've hit your usage limit")

    def claude(*a, **k):
        calls["claude"].append(k["model"])
        return dict(OK)

    monkeypatch.setattr(llm_cli, "codex_json", codex)
    monkeypatch.setattr(llm_cli, "claude_json", claude)
    r1 = review_gpt.review("paper", {}, 1)
    r2 = review_gpt.review("paper", {}, 2)
    assert calls["codex"] == 1 and calls["claude"] == ["opus", "opus"]
    assert r1["model"].startswith("claude opus (GPT unavailable") and r2["verdict"] == "approve"


def test_missing_codex_goes_straight_to_claude(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: None if name == "codex" else "/bin/claude")
    monkeypatch.setattr(llm_cli, "codex_json", lambda *a: pytest.fail("codex must not run"))
    monkeypatch.setattr(llm_cli, "claude_json", lambda *a, **k: dict(OK))
    assert "codex not installed" in review_gpt.review("paper", {}, 1)["model"]
    assert llm_cli.available() == []


def test_claude_limit_too_stops_the_run(monkeypatch):
    def limit(*a, **k):
        raise llm_cli.UsageLimit("usage limit")
    monkeypatch.setattr(llm_cli, "codex_json", limit)
    monkeypatch.setattr(llm_cli, "claude_json", limit)
    with pytest.raises(llm_cli.UsageLimit):
        review_gpt.review("paper", {}, 1)
