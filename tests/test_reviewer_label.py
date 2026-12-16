"""verified_by names the model that actually reviewed (GPT, or the Claude fallback, D032)."""
from pipeline.curate import reviewer_label


def test_gpt_only():
    assert reviewer_label(["codex default", "codex default"]).startswith("GPT ")


def test_fallback_only_says_gpt_was_unavailable():
    label = reviewer_label(["claude opus (GPT unavailable: usage limit)"])
    assert label.startswith("Claude ") and "GPT unavailable" in label


def test_mixed_rounds_name_both():
    label = reviewer_label(["codex default", "claude opus (GPT unavailable: x)"])
    assert "GPT" in label and "Claude" in label
