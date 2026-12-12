# Phase 1 — inventory and metadata (2026-12-11)

Source: Semantic Scholar batch lookup of all 205 papers (`scripts/audit_inventory.py`; raw data in
`s2-raw.json`, table in `inventory.csv`). One paper not found: `singla-2022` (DOI only; check by hand).

## Applied
- **90 venues corrected** from `arXiv` to the venue where the paper appeared (list in
  `venue-corrections.txt`). Spot-checked against known cases: DiT → ICCV, LDM → CVPR, SD3 → ICML,
  flow matching / rectified flow / REPA → ICLR, VAR / MAR → NeurIPS, ControlNet → ICCV. All right.
  Workshop versions were left alone for a person to judge.
- After correction: 107 of 205 papers have a strong venue (owner's list, PLAN.md).

## Flags for Phase 3 (not applied: each needs the paper read and placed first)

### Tier probably inflated: `landmark`/`core`, no strong venue, under 30 citations a year (19)
A paper the atlas calls core should be one a viewer must know. These may still be right (a recent
system report can be core on day one), but each must justify its tier.

| paper | tier | citations | age (months) | S2 venue |
|---|---|---|---|---|
| stream-2026 | core | 0 | 6 | arXiv.org |
| tm-demystify-2025 | core | 1 | 14 | arXiv.org |
| pixel-survey-2026 | core | 5 | 5 | arXiv.org |
| llada-image-2026 | core | 6 | 3 | arXiv.org |
| didae-2026 | core | 7 | 11 | arXiv.org |
| genfirst-2026 | core | 7 | 4 | arXiv.org |
| diffchest-2024 | core | 9 | 27 | Cell Reports Medicine |
| rpiae-2026 | core | 9 | 9 | arXiv.org |
| latent-diffusability-2026 | core | 14 | 6 | arXiv.org |
| hyperdit-2026 | core | 18 | 7 | arXiv.org |
| pixel-t2i-empirical-2026 | core | 18 | 4 | arXiv.org |
| pae-2026 | core | 19 | 7 | arXiv.org |
| pixcell-2025 | core | 23 | 18 | arXiv.org |
| edify-image-2024 | core | 29 | 25 | arXiv.org |
| frd-2024 | core | 32 | 24 | Medical Image Anal. |
| biomedjourney-2023 | core | 40 | 38 | arXiv.org |
| idea2img-2023 | core | 42 | 38 | arXiv.org |
| synthrad-2024 | core | 42 | 33 | - |
| diff-scm-2022 | core | 139 | 58 | CLEaR |

### Archive candidates under the owner's rule: no strong venue, at least 12 months old, under 10 citations a year (4)
Under 12 months old is exempt (too early to judge by citations), and gets `emerging` at most.

| paper | tier | citations | age (months) |
|---|---|---|---|
| tm-demystify-2025 | core | 1 | 14 |
| causal-adapter-2025 | strong-followup | 7 | 15 |
| diffchest-2024 | core | 9 | 27 |
| staindiffuser-2024 | strong-followup | 27 | 33 |

Medical papers need a different yardstick: the field cites less, and journals such as Cell Reports
Medicine and EBioMedicine count as strong for it. Judge those in Phase 3 with that in mind.
