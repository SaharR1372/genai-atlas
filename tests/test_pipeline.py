"""
Tests for the living-update pipeline's filtering logic. No network calls: every test
feeds synthetic candidates through the scorer.

The precision of this filter is the whole value of the pipeline — without the core-topic
gate, LLM and perception papers flood the review queue, which is exactly what happened
on the first live run.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.discover import Candidate  # noqa: E402
from pipeline.score import assess, load_atlas_index, _norm_title  # noqa: E402


@pytest.fixture(scope="module")
def atlas():
    return load_atlas_index()


def cand(title, abstract="", authors=None, arxiv="2699.99999", upvotes=None):
    return Candidate(
        arxiv=arxiv, title=title, abstract=abstract, authors=authors or [],
        published="2026-09-01", hf_upvotes=upvotes,
    )


def test_image_generation_paper_is_admitted(atlas):
    a = assess(
        cand(
            "Scaling Text-to-Image Diffusion Transformers with Better Latents",
            "We train a diffusion transformer for text-to-image generation. Code is available at github.com/x.",
            authors=["Saining Xie"],
        ),
        atlas,
    )
    assert a.excluded_by is None
    assert "generation" in a.sections
    assert a.admitted


def test_llm_agent_paper_is_rejected(atlas):
    """The failure mode from the first live run: agent/LLM work shares the vocabulary."""
    a = assess(
        cand(
            "NeoHorse-1: Recursive Self-Improvement via Agentic Post-Training",
            "We present a generative model trained with a post-training recipe for agentic reasoning.",
        ),
        atlas,
    )
    assert not a.admitted
    assert a.excluded_by is not None


def test_depth_estimation_paper_is_rejected(atlas):
    a = assess(
        cand(
            "Marigold V2: Revisiting Diffusion Transformers for Monocular Depth Estimation",
            "We adapt a latent diffusion model for depth estimation from a single image.",
        ),
        atlas,
    )
    assert not a.admitted
    assert a.excluded_by == "depth estimation"


def test_video_paper_is_rejected_per_d005(atlas):
    a = assess(
        cand(
            "A Flow Matching Approach to Text-to-Video Generation",
            "We extend rectified flow to video generation.",
        ),
        atlas,
    )
    assert not a.admitted
    assert a.excluded_by is not None


def test_paper_without_core_topic_is_rejected(atlas):
    """Mentioning 'latent space' or 'generative model' alone is not enough."""
    a = assess(
        cand(
            "On the Geometry of Latent Spaces in Contrastive Learning",
            "We study the latent space of a generative model for representation learning.",
        ),
        atlas,
    )
    assert not a.admitted
    assert a.excluded_by == "no core image-generation term"


def test_core_topic_in_title_scores_higher_than_in_abstract_only(atlas):
    in_title = assess(
        cand("Image Editing with Better Priors", "We do things."), atlas
    )
    in_abstract = assess(
        cand("Better Priors", "We study image editing with better priors."), atlas
    )
    assert in_title.score > in_abstract.score


def test_paper_already_in_atlas_is_flagged_duplicate(atlas):
    """RAE is in the atlas at 2510.11690; rediscovering it must not create a candidate."""
    a = assess(
        cand("Diffusion Transformers with Representation Autoencoders",
             "...", arxiv="2510.11690"),
        atlas,
    )
    assert a.duplicate_of is not None
    assert not a.admitted


def test_duplicate_detected_by_title_when_arxiv_id_differs(atlas):
    a = assess(
        cand("Diffusion Transformers with Representation Autoencoders",
             "...", arxiv="2699.00001"),
        atlas,
    )
    assert a.duplicate_of == "title match"


def test_hf_upvotes_raise_the_score(atlas):
    quiet = assess(cand("Image Generation with X", "text-to-image diffusion model"), atlas)
    loud = assess(cand("Image Generation with X", "text-to-image diffusion model", upvotes=200), atlas)
    assert loud.score > quiet.score


def test_title_normalisation_ignores_punctuation_and_case():
    assert _norm_title("Foo-Bar: A Study!") == _norm_title("foo bar a study")


# ---- regressions from the Dec 2026 queue (substring matching admitted junk) ----

def test_terms_match_whole_words_only():
    from pipeline.score import has_term
    assert has_term("mit", "researchers at MIT")
    assert not has_term("mit", "we submit a method")
    assert has_term("vae", "two VAEs are compared")
    assert not has_term("eth", "our method")


def test_atlas_acronym_does_not_match_ordinary_word(atlas):
    from pipeline.score import _names_atlas_paper
    assert _names_atlas_paper("STREAM", "we compare against STREAM")
    assert not _names_atlas_paper("STREAM", "downstream tasks and a data stream")


def test_quantum_and_agent_papers_are_excluded(atlas):
    for title in (
        "Quantum Reservoir Computing as a Denoiser for Diffusion-Based Image Generation",
        "OmniSyntax: Code as a Unified Multimodal Representation for Agents",
    ):
        a = assess(cand(title, "A diffusion model for image generation."), atlas)
        assert a.excluded_by is not None, title


def test_lookback_widens_to_cover_a_gap():
    from datetime import datetime, timezone
    from pipeline import config
    from pipeline.run import lookback_days, queue_size
    now = datetime(2026, 12, 11, tzinfo=timezone.utc)
    assert lookback_days({}, now) == config.LOOKBACK_DAYS
    assert lookback_days({"last_run": "2026-12-09T06:00:00+00:00"}, now) == config.LOOKBACK_DAYS
    assert lookback_days({"last_run": "2026-09-10T01:36:24+00:00"}, now) == 92
    assert lookback_days({"last_run": "2025-01-01T00:00:00+00:00"}, now) == config.MAX_LOOKBACK_DAYS
    assert queue_size(4) == config.QUEUE_MIN
    assert queue_size(92) == 64


def test_queue_cap_drops_lowest_scores_and_keeps_held(tmp_path, monkeypatch):
    import yaml
    from pipeline import config
    from pipeline.run import cap_queue
    monkeypatch.setattr(config, "CANDIDATES", tmp_path)
    for i, score in enumerate([3, 9, 5, 7]):
        (tmp_path / f"c{i}.yaml").write_text(yaml.safe_dump({"_review": {"score": score}}))
    (tmp_path / "held.yaml").write_text(yaml.safe_dump(
        {"_review": {"score": 0, "curation": {"status": "held"}}}))
    assert sorted(cap_queue(cap=2)) == ["c0", "c2"]
    assert sorted(f.stem for f in tmp_path.glob("*.yaml")) == ["c1", "c3", "held"]
