"""Long papers: what is cut, and what must stay. No network."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import sources  # noqa: E402


@pytest.fixture(autouse=True)
def small_limits(monkeypatch):
    monkeypatch.setattr(sources, "MAX_CHARS", 1000)
    monkeypatch.setattr(sources, "TAIL_CHARS", 300)


def test_short_text_is_unchanged():
    assert sources.shorten("x" * 1000) == ("x" * 1000, False)


def test_appendix_is_cut_first():
    text = "m" * 800 + "\nLimitations: one seed.\nReferences\n" + "a" * 900
    out, cut = sources.shorten(text)
    assert cut and "Limitations: one seed." in out and out.endswith(sources.CUT_END)
    assert sources.CUT_MIDDLE not in out


def test_long_main_text_keeps_its_limitations():
    text = "START" + "m" * 1500 + "\nLimitations: one seed.\nReferences\n" + "a" * 500
    out, cut = sources.shorten(text)
    assert cut and out.startswith("START") and "Limitations: one seed." in out
    assert sources.CUT_MIDDLE in out and "aaa" not in out


def test_contents_list_heading_is_ignored():
    text = "References\n" + "m" * 1500 + "\nLimitations: one seed.\nReferences\n" + "a" * 500
    assert "Limitations: one seed." in sources.shorten(text)[0]


def test_no_reference_heading_keeps_the_start():
    out, cut = sources.shorten("m" * 2000)
    assert cut and out == "m" * 1000 + sources.CUT_END
