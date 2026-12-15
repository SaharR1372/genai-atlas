"""fetch_citations: exact matches only, old counts kept on failure (D035). No network."""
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
