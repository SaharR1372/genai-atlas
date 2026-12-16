"""pipeline.relate: candidates from the text, quote verification, judge filter, no duplicates (D037).
Stubs only: tests/conftest.py refuses real model calls."""
import json

import yaml

from pipeline import relate

PAPERS = {
    "ddpm-2020": {"id": "ddpm-2020", "short": "DDPM", "title": "Denoising Diffusion Probabilistic Models",
                  "date": "2020-06"},
    "ldm-2022": {"id": "ldm-2022", "short": "LDM / Stable Diffusion",
                 "title": "High-Resolution Image Synthesis with Latent Diffusion Models", "date": "2021-12"},
    "dit-2023": {"id": "dit-2023", "short": "DiT", "title": "Scalable Diffusion Models with Transformers",
                 "date": "2022-12", "summary": "A transformer backbone in LDM's latent.",
                 "explained": {"method": "Trains in the LDM latent space."}},
    "later-2026": {"id": "later-2026", "short": "Later", "title": "A Paper From Later On", "date": "2026-01"},
}

TEXT = ("We build on Latent Diffusion Models (LDM) and train a transformer in its latent space, replacing "
        "the U-Net. Our objective follows DDPM exactly. Later work is not cited. "
        "References: High-Resolution Image Synthesis with Latent Diffusion Models.")


def test_aliases_split_compound_short_names():
    assert relate.aliases(PAPERS["ldm-2022"]) == ["LDM / Stable Diffusion", "LDM", "Stable Diffusion"]
    assert relate.aliases({"short": "Singla et al."}) == []


def test_candidates_are_earlier_mentioned_papers_entry_named_first():
    c = relate.candidates(PAPERS["dit-2023"], PAPERS, TEXT)
    assert [x["id"] for x in c] == ["ldm-2022", "ddpm-2020"]
    assert c[0]["in_entry"] is True
    assert "later-2026" not in [x["id"] for x in c]


def test_whole_word_matching():
    p = {"short": "MAR", "title": "x"}
    assert relate.mentions("MARS and MARCH", p) == []
    assert relate.mentions("as in MAR, we", p) == [6]


def test_quote_must_be_verbatim_after_normalizing_whitespace():
    nt = relate.norm(TEXT)
    assert relate.quote_ok("We build on Latent Diffusion Models (LDM)   and train a\ntransformer", nt)
    assert not relate.quote_ok("We build upon Latent Diffusion Models and train a transformer", nt)
    assert not relate.quote_ok("Our objective", nt)  # too short to be evidence


def _setup(tmp_path, monkeypatch, existing=None):
    data = tmp_path / "data"
    (data / "relations").mkdir(parents=True)
    if existing:
        (data / "relations" / "generation.yaml").write_text(yaml.safe_dump(existing))
    monkeypatch.setattr(relate.config, "DATA", data)
    monkeypatch.setattr(relate, "OUT", data / "relations" / "generated.yaml")
    monkeypatch.setattr(relate, "LOG_DIR", data / "monitor" / "relate")
    import pipeline.organize as org
    monkeypatch.setattr(org, "validates", lambda: (True, ""))
    return data


def test_relate_one_keeps_only_verbatim_judge_approved_new_edges(tmp_path, monkeypatch):
    data = _setup(tmp_path, monkeypatch, existing=[
        {"from": "dit-2023", "to": "ddpm-2020", "type": "uses_objective_from", "evidence": "x",
         "confidence": "high", "added_by": "sonnet", "status": "verified"}])
    monkeypatch.setattr(relate, "propose", lambda stdin: {"relations": [
        {"to": "ldm-2022", "type": "builds_on", "confidence": "high",
         "quote": "We build on Latent Diffusion Models (LDM) and train a transformer in its latent space"},
        {"to": "ddpm-2020", "type": "uses_objective_from", "confidence": "high",
         "quote": "Our objective follows DDPM exactly. Later work is not cited."},
        {"to": "ldm-2022", "type": "replaces", "confidence": "medium",
         "quote": "We completely replace Latent Diffusion Models with something else entirely"},
    ]})
    seen = {}
    monkeypatch.setattr(relate, "judge", lambda stdin: seen.setdefault("s", stdin) and
                        {"verdicts": [{"index": 0, "supported": True, "reason": "ok"}]})
    log = relate.relate_one("dit-2023", PAPERS, TEXT)
    assert log["outcome"] == "applied"
    assert [(e["to"], e["type"]) for e in log["edges"]] == [("ldm-2022", "builds_on")]
    whys = {d["to"] + d["type"]: d["why"] for d in log["dropped"]}
    assert "already exists" in whys["ddpm-2020uses_objective_from"]
    assert "verbatim" in whys["ldm-2022replaces"]
    written = yaml.safe_load((data / "relations" / "generated.yaml").read_text())
    assert written[0]["added_by"] == "pipeline" and written[0]["status"] == "verified"
    assert written[0]["evidence"].startswith("“We build on")
    assert json.loads((data / "monitor" / "relate" / "dit-2023.json").read_text())["outcome"] == "applied"


def test_judge_rejection_and_failed_validation_write_nothing(tmp_path, monkeypatch):
    data = _setup(tmp_path, monkeypatch)
    q = "We build on Latent Diffusion Models (LDM) and train a transformer in its latent space"
    monkeypatch.setattr(relate, "propose", lambda s: {"relations": [
        {"to": "ldm-2022", "type": "builds_on", "confidence": "high", "quote": q}]})
    monkeypatch.setattr(relate, "judge", lambda s: {"verdicts": [{"index": 0, "supported": False, "reason": "no"}]})
    assert relate.relate_one("dit-2023", PAPERS, TEXT)["outcome"] == "no-change"
    assert not (data / "relations" / "generated.yaml").exists()

    import pipeline.organize as org
    (data / "monitor" / "relate" / "dit-2023.json").unlink()
    monkeypatch.setattr(relate, "judge", lambda s: {"verdicts": [{"index": 0, "supported": True, "reason": "ok"}]})
    monkeypatch.setattr(org, "validates", lambda: (False, "boom"))
    assert relate.relate_one("dit-2023", PAPERS, TEXT)["outcome"] == "reverted"
    assert not (data / "relations" / "generated.yaml").exists()


def test_todo_skips_logged_papers_newest_first(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    relate.LOG_DIR.mkdir(parents=True)
    (relate.LOG_DIR / "dit-2023.json").write_text("{}")
    assert relate.todo(PAPERS) == ["later-2026", "ldm-2022", "ddpm-2020"]
