"""The review falls back to Claude when GPT is unavailable. All model calls are stubbed."""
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


def test_codex_reason_is_read_from_its_error_line(monkeypatch, tmp_path):
    """codex echoes the prompt last; the usage-limit message is on an ERROR line before it."""
    import subprocess
    import types
    stderr = ("session id: x\nERROR: You've hit your usage limit. Try again at Dec 22nd.\n"
              "user\n" + "paper text with no marker words " * 40)
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: types.SimpleNamespace(returncode=1, stderr=stderr, stdout=""))
    import importlib
    fresh = importlib.reload(importlib.import_module("pipeline.llm_cli"))
    with pytest.raises(fresh.UsageLimit) as e:
        fresh.codex_json("instructions", "paper", {"type": "object"})
    assert "usage limit" in str(e.value) and "paper text" not in str(e.value)


def test_reason_starts_with_the_reset_time():
    msg = ("codex exited 1: ERROR: You've hit your usage limit. " + "Upgrade or buy credits. " * 12
           + "or try again at Jan 1st, 2027 3:12 PM.")
    assert review_gpt._down_reason(msg).startswith("try again at Jan 1st, 2027 3:12 PM; codex exited 1")
    assert review_gpt._down_reason("codex not signed in") == "codex not signed in"


def test_second_round_sees_its_own_first_review(monkeypatch):
    seen = []
    monkeypatch.setattr(llm_cli, "codex_json", lambda task, payload, schema: seen.append(payload) or dict(OK))
    first = {"verdict": "revise", "issues": [{"field": "summary", "problem": "drop the tag"}], "notes": "n", "model": "m"}
    review_gpt.review("paper", {}, 1)
    review_gpt.review("paper", {}, 2, first)
    assert "<your_previous_review>" not in seen[0]
    assert "drop the tag" in seen[1] and review_gpt.PREVIOUS_RULE in seen[1]
