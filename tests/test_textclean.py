from pipeline import curate, textclean


def test_latex_becomes_plain_text():
    t = r"We train \\textbf{M}ult\\textbf{I}-Modal nets at 128$\\times$128, \\ie, 5.8\\% better, $\\epsilon$-prediction.".replace("\\\\", "\\")
    assert textclean.clean(t) == "We train MultI-Modal nets at 128×128, i.e., 5.8% better, ε-prediction."


def test_plain_text_is_unchanged():
    t = "PixArt costs about $26,000, 10% of SD. Sets like {1, 2} stay."
    assert textclean.clean("A plain abstract, 10% better.") == "A plain abstract, 10% better."
    assert "26,000" in textclean.clean(t)


def test_code_link():
    assert textclean.code_link("Code: https://github.com/a/b-c.") == "https://github.com/a/b-c"
    assert textclean.code_link("no link") is None


def test_short_records_are_not_refetched(monkeypatch):
    import pipeline.add
    monkeypatch.setattr(pipeline.add, "fetch_meta", lambda a: (_ for _ in ()).throw(AssertionError("no fetch")))
    doc = {"arxiv": "1", "summary": "short", "authors": ["A"]}
    assert curate.complete_record(doc) == doc
