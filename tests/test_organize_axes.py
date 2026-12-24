from pipeline.organize import merged_axes


def test_metric_tags_survive_a_retag_that_omits_them():
    paper = {"axes": {"objective": ["flow-matching"], "evaluation": ["fid", "clip-score"]}}
    prop = {"axes": {"objective": ["rectified-flow"], "evaluation": []}}
    assert merged_axes(paper, prop) == {"objective": ["rectified-flow"], "evaluation": ["fid", "clip-score"]}


def test_proposal_metric_tags_win_when_given():
    paper = {"axes": {"evaluation": ["fid"]}}
    prop = {"axes": {"objective": ["x"], "evaluation": ["nfe"]}}
    assert merged_axes(paper, prop)["evaluation"] == ["nfe"]


def test_paper_with_only_metric_tags_still_needs_axes():
    from pipeline.organize import needs
    assert "axes" in needs({"id": "p", "axes": {"evaluation": ["fid"]}}, {})
    assert "axes" not in needs({"id": "p", "axes": {"objective": ["x"], "evaluation": ["fid"]}}, {})
