"""Discovery gives a peer-reviewed paper (venue in its arXiv comment) a score bump; workshops do not count."""
from pipeline.discover import Candidate
from pipeline.score import assess


def _cand(comment: str) -> Candidate:
    return Candidate(arxiv="2601.00001", title="Latent diffusion transformers for image generation",
                     abstract="We study diffusion transformers for text-to-image generation in a latent space.",
                     authors=["A. Author"], published="2026-01-01", categories=["cs.CV"], comment=comment)


def test_accepted_venue_scores_higher():
    atlas = {"arxiv_ids": set(), "titles": set(), "papers": {}}
    plain, accepted = assess(_cand(""), atlas), assess(_cand("Accepted at ICLR 2026"), atlas)
    assert accepted.score > plain.score
    assert any(r == "accepted at ICLR 2026" for r in accepted.reasons)


def test_workshop_is_not_a_venue():
    atlas = {"arxiv_ids": set(), "titles": set(), "papers": {}}
    assert not any(r.startswith("accepted at") for r in assess(_cand("ICLR 2026 workshop"), atlas).reasons)
