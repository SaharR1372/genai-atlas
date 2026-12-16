"""pipeline.results: benchmark detection, verbatim quotes that contain the value, judge filter,
no duplicate benchmark per paper. Stubs only: tests/conftest.py refuses real model calls."""
import json

import yaml

from pipeline import results

PAPERS = {"decq-2026": {"id": "decq-2026", "short": "DecQ", "title": "DecQ", "summary": "A tokenizer."}}

TEXT = ("We evaluate class-conditional generation on ImageNet 256×256 and report FID. "
        "DecQ achieves an FID of 1.41 without guidance and 1.05 with guidance.\n\n"
        "Table 2\nRAE [4]\n800\n839M\n1.51\n242.9\nDecQ\n800\n841M\n1.41\n251.9\n"
        "On GenEval our text-to-image variant reaches 84.0 overall.")

BENCHES = {
    "imagenet256-gfid": {"name": "ImageNet 256x256 gFID", "metric": "gFID-50K", "higher_is_better": False, "notes": "50K"},
    "imagenet256-rfid": {"name": "rFID", "metric": "rFID", "higher_is_better": False, "notes": "recon"},
    "geneval": {"name": "GenEval", "metric": "overall", "higher_is_better": True, "notes": "0-1"},
    "dpg-bench": {"name": "DPG-Bench", "metric": "overall", "higher_is_better": True, "notes": "dense"},
}


def test_benchmarks_detected_only_when_all_patterns_match():
    assert results.benchmarks_in(TEXT, list(BENCHES)) == ["imagenet256-gfid", "geneval"]
    assert results.benchmarks_in("FID on CIFAR-10", ["imagenet256-gfid"]) == []


def test_value_must_be_in_quote_geneval_on_either_scale():
    assert results.value_in_quote(1.05, "an FID of 1.41 without guidance and 1.05 with guidance", "imagenet256-gfid")
    assert not results.value_in_quote(1.5, "an FID of 1.51 and 1.41", "imagenet256-gfid")
    assert results.value_in_quote(0.84, "reaches 84.0 overall", "geneval")
    assert not results.value_in_quote(0.84, "reaches 84.0 overall", "dpg-bench")
    assert results.normalize_value({"benchmark": "geneval", "value": 84.0})["value"] == 0.84
    assert results.normalize_value({"benchmark": "dpg-bench", "value": 0.8748})["value"] == 87.48
    r = results.normalize_value({"benchmark": "imagenet256-rfid", "value": 0.5, "guidance": "none"})
    assert r["guidance"] == "n/a" and results.result_id("x", "imagenet256-rfid", r["guidance"], set()) == "res-x-rfid"


def test_table_rows_are_quotable_after_whitespace_normalization():
    nt = results.norm(TEXT)
    assert results.quote_ok("DecQ 800 841M 1.41 251.9", nt)


def _setup(tmp_path, monkeypatch, existing=()):
    data = tmp_path / "data"
    (data / "results").mkdir(parents=True)
    (data / "benchmarks").mkdir()
    for k, v in BENCHES.items():
        (data / "benchmarks" / f"{k}.yaml").write_text(yaml.safe_dump({"id": k, **v}))
    for r in existing:
        (data / "results" / f"{r['id']}.yaml").write_text(yaml.safe_dump(r))
    monkeypatch.setattr(results.config, "DATA", data)
    monkeypatch.setattr(results, "OUT_DIR", data / "results")
    monkeypatch.setattr(results, "LOG_DIR", data / "monitor" / "results")
    import pipeline.organize as org
    monkeypatch.setattr(org, "validates", lambda: (True, ""))
    return data


def _r(**kw):
    base = {"benchmark": "imagenet256-gfid", "value": 1.05, "setting": "DecQ, 841M", "source": "Table 2",
            "guidance": "AutoGuidance", "budget": "800 epochs", "params": "841M", "nfe": None, "caveat": None,
            "quote": "DecQ achieves an FID of 1.41 without guidance and 1.05 with guidance.", "guidance_quote": ""}
    return {**base, **kw}


def test_keeps_verbatim_judge_approved_results(tmp_path, monkeypatch):
    data = _setup(tmp_path, monkeypatch)
    monkeypatch.setattr(results, "propose", lambda s: {"results": [
        _r(),
        _r(value=1.41, guidance="none", quote="DecQ 800 841M 1.41 251.9"),
        _r(value=1.2, quote="DecQ achieves an FID of 1.41 without guidance"),          # value not in quote
        _r(benchmark="geneval", value=84.0, guidance="n/a", quote="our text-to-image variant reaches 84.0 overall"),
        _r(benchmark="dpg-bench", value=80.0, quote="We invented this sentence entirely"),  # not asked + not verbatim
    ]})
    monkeypatch.setattr(results, "judge", lambda s: {"verdicts": [
        {"index": 0, "supported": True, "reason": "ok"}, {"index": 1, "supported": True, "reason": "ok"},
        {"index": 2, "supported": False, "reason": "geneval is a different model"}]})
    log = results.results_one("decq-2026", PAPERS, TEXT)
    assert log["outcome"] == "applied"
    assert [(e["id"], e["value"], e["guidance"]) for e in log["results"]] == [
        ("res-decq-2026-gfid", 1.05, "AutoGuidance"), ("res-decq-2026-gfid-ng", 1.41, "none")]
    whys = [d["why"] for d in log["dropped"]]
    assert any("does not contain the value" in w for w in whys)
    assert any("not among those asked" in w for w in whys)
    assert [r["value"] for r in log["rejected_by_judge"]] == [0.84]
    w = yaml.safe_load((data / "results" / "res-decq-2026-gfid.yaml").read_text())
    assert w["type"] == "result" and w["paper"] == "decq-2026" and w["self_reported_baseline"] is False
    assert json.loads((data / "monitor" / "results" / "decq-2026.json").read_text())["outcome"] == "applied"


def test_existing_benchmark_is_not_asked_and_failed_validation_reverts(tmp_path, monkeypatch):
    data = _setup(tmp_path, monkeypatch, existing=[
        {"id": "res-x", "type": "result", "paper": "decq-2026", "benchmark": "imagenet256-gfid", "value": 1.0,
         "setting": "s"}])
    asked = {}
    monkeypatch.setattr(results, "propose", lambda s: asked.setdefault("s", s) and {"results": [
        _r(benchmark="geneval", value=84.0, guidance="n/a", quote="our text-to-image variant reaches 84.0 overall")]})
    monkeypatch.setattr(results, "judge", lambda s: {"verdicts": [{"index": 0, "supported": True, "reason": "ok"}]})
    import pipeline.organize as org
    monkeypatch.setattr(org, "validates", lambda: (False, "boom"))
    log = results.results_one("decq-2026", PAPERS, TEXT)
    assert log["benchmarks"] == ["geneval"]
    assert "imagenet256-gfid" not in asked["s"].split("<benchmark id=")[1][:30]
    assert log["outcome"] == "reverted"
    assert sorted(p.name for p in (data / "results").glob("*.yaml")) == ["res-x.yaml"]


def test_guidance_quote_must_be_verbatim(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    monkeypatch.setattr(results, "propose", lambda s: {"results": [_r(guidance_quote="We use AutoGuidance at 1.6.")]})
    monkeypatch.setattr(results, "judge", lambda s: (_ for _ in ()).throw(AssertionError("called")))
    log = results.results_one("decq-2026", PAPERS, TEXT)
    assert "guidance quote" in log["dropped"][0]["why"] and log["outcome"] == "no-change"


def test_nothing_to_ask_means_no_model_call(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    monkeypatch.setattr(results, "propose", lambda s: (_ for _ in ()).throw(AssertionError("called")))
    log = results.results_one("decq-2026", PAPERS, "A paper about medical segmentation.")
    assert log["outcome"] == "no-change" and log["benchmarks"] == []
