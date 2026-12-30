"""fetch_citations: exact matches only, old counts kept on failure. No network."""
import importlib.util
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("fc", ROOT / "scripts" / "fetch_citations.py")
fc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fc)


def test_title_match_must_be_exact_and_same_era(monkeypatch):
    monkeypatch.setattr(fc.time, "sleep", lambda s: None)
    monkeypatch.setattr(fc, "get", lambda params: [
        {"display_name": "MeanFlow Transformers with Representation Autoencoders", "cited_by_count": 11, "publication_year": 2025},
        {"display_name": "Diffusion Transformers with Representation Autoencoders", "cited_by_count": 300, "publication_year": 2019},
    ])
    assert fc.by_title("Diffusion Transformers with Representation Autoencoders", 2025) is None
    monkeypatch.setattr(fc, "get", lambda params: [
        {"display_name": "Diffusion transformers with representation autoencoders.", "cited_by_count": 120, "publication_year": 2026},
    ])
    assert fc.by_title("Diffusion Transformers with Representation Autoencoders", 2025) == 120


def test_failed_lookup_keeps_previous_count(tmp_path, monkeypatch):
    papers = tmp_path / "data" / "papers"
    papers.mkdir(parents=True)
    (papers / "a.yaml").write_text(yaml.safe_dump({"id": "a", "arxiv": "2401.00001", "title": "A", "date": "2024-01"}))
    (papers / "b.yaml").write_text(yaml.safe_dump({"id": "b", "arxiv": "2401.00002", "title": "B", "date": "2024-01"}))
    out = tmp_path / "data" / "citations.json"
    out.write_text(json.dumps({"b": {"count": 7, "fetched": "2000-01-01", "source": "x"}}))
    monkeypatch.setattr(fc, "ROOT", tmp_path)
    monkeypatch.setattr(fc, "OUT", out)
    monkeypatch.setattr(fc.time, "sleep", lambda s: None)
    monkeypatch.setattr(fc, "by_doi", lambda arxivs: {"2401.00001": 42})
    monkeypatch.setattr(fc, "by_title", lambda t, y: None)
    monkeypatch.setattr("sys.argv", ["fetch_citations.py"])
    fc.main()
    got = json.loads(out.read_text())
    assert got["a"]["count"] == 42 and got["a"]["source"] == "openalex-arxiv-doi"
    assert got["b"]["count"] == 7


def test_emerging_only_for_recent_papers():
    from datetime import date
    from pipeline import curate
    today = date(2026, 12, 15)
    assert curate.entry_tier("emerging", "2015-03", today) == "strong-followup"
    assert curate.entry_tier("emerging", "2026-09", today) == "emerging"
    assert curate.entry_tier("watchlist", "2015-03", today) == "watchlist"
    assert curate.entry_tier("emerging", "", today) == "emerging"


def test_venue_from_arxiv_comment():
    from pipeline import curate
    assert curate.entry_venue("ICLR 2025") == {"name": "ICLR", "year": 2025, "status": "conference"}
    assert curate.entry_venue("Accepted in Neurips 2022") == {"name": "NeurIPS", "year": 2022, "status": "conference"}
    assert curate.entry_venue("CVPR 2024 Workshop on Generative Models") == {"name": "arXiv", "status": "preprint"}
    assert curate.entry_venue("Code at github.com/x") == {"name": "arXiv", "status": "preprint"}
    assert curate.entry_venue("TPAMI 2024") == {"name": "TPAMI", "year": 2024, "status": "journal"}


def test_short_titles_and_old_zeros_are_unknown(tmp_path, monkeypatch):
    papers = tmp_path / "data" / "papers"
    papers.mkdir(parents=True)
    (papers / "d.yaml").write_text(yaml.safe_dump({"id": "d", "arxiv": "2508.10104", "title": "DINOv3", "date": "2025-08"}))
    (papers / "z.yaml").write_text(yaml.safe_dump({"id": "z", "arxiv": "2401.00003", "title": "A Paper With Long Title", "date": "2020-01"}))
    (papers / "s.yaml").write_text(yaml.safe_dump({"id": "s", "arxiv": "2401.00004", "title": "A Split Record Paper Title", "date": "2022-01"}))
    out = tmp_path / "data" / "citations.json"
    monkeypatch.setattr(fc, "ROOT", tmp_path)
    monkeypatch.setattr(fc, "OUT", out)
    monkeypatch.setattr(fc.time, "sleep", lambda s: None)
    monkeypatch.setattr(fc, "by_doi", lambda arxivs: {"2401.00003": 0, "2401.00004": 3})
    calls = []
    monkeypatch.setattr(fc, "by_title", lambda t, y: calls.append(t) or (900 if "Split" in t else None))
    monkeypatch.setattr("sys.argv", ["fetch_citations.py"])
    fc.main()
    got = json.loads(out.read_text())
    assert "DINOv3" not in calls and "d" not in got
    assert "z" not in got
    assert got["s"]["count"] == 900


def test_refresh_stops_at_the_time_limit(tmp_path, monkeypatch, capsys):
    papers = tmp_path / "data" / "papers"
    papers.mkdir(parents=True)
    for k, pid in enumerate("abc"):
        (papers / f"{pid}.yaml").write_text(yaml.safe_dump(
            {"id": pid, "arxiv": f"2401.0000{k}", "title": pid.upper(), "date": "2024-01"}))
    out = tmp_path / "data" / "citations.json"
    out.write_text(json.dumps({"a": {"count": 5, "fetched": "2001-01-01", "source": "x"},
                               "b": {"count": 7, "fetched": "2000-01-01", "source": "x"}}))
    clock = iter([0, 1, 700, 700, 700])   # start, first paper, then past the limit
    monkeypatch.setattr(fc, "ROOT", tmp_path)
    monkeypatch.setattr(fc, "OUT", out)
    monkeypatch.setattr(fc, "_deadline", float("inf"))
    monkeypatch.setattr(fc.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(fc, "by_doi", lambda arxivs: {"2401.00000": 60, "2401.00001": 70, "2401.00002": 80})
    monkeypatch.setattr("sys.argv", ["fetch_citations.py"])
    fc.main()
    got = json.loads(out.read_text())
    assert got["b"]["count"] == 70 and got["a"]["count"] == 5 and "c" not in got
    assert "2 left for the next run" in capsys.readouterr().out
