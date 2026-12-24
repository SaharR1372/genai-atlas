import pytest

import scripts.publish_held as ph  # noqa: E402


def test_apply_edits_exact_once_and_lists_replaced():
    d = {"explained": {"idea": "remove the noise step by step"}, "lines": []}
    out = ph.apply(d, [{"field": "explained.idea", "old": "the noise", "new": "the predicted noise"},
                       {"field": "lines", "old": None, "new": ["line-x"]}])
    assert out["explained"]["idea"] == "remove the predicted noise step by step" and out["lines"] == ["line-x"]
    with pytest.raises(ValueError):
        ph.apply(d, [{"field": "explained.idea", "old": "absent", "new": "x"}])


def test_last_draft_skips_final_approval():
    log = {"rounds": [{"step": "claude-draft", "output": {"v": 1}}, {"step": "claude-revise-1", "output": {"v": 2}},
                      {"step": "gpt-review-2", "output": {}}, {"step": "claude-final", "output": {"decision": "hold"}}]}
    assert ph.last_draft(log) == {"v": 2}
