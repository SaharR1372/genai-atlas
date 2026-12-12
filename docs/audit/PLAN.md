# Full correctness audit of the atlas (started 2026-12-11)

**Why.** The owner will build a YouTube series on generative vision from this atlas. Every
category, every placement and every explanation has to be right, and the structure has to be
one a viewer can follow: categories, methods, conditioning, and so on.

**Progress lives in `docs/audit/LOG.md`.** Read its "Where we are" block first when resuming.
Every step writes its results to `docs/audit/` before moving on, so a usage-limit stop loses at
most the step in flight.

## What "correct" means here

1. **Structure.** Each section, design axis and research line is defined correctly, and the
   lines don't overlap without saying so. Each line sits on the right axis. Nothing a newcomer
   would expect is missing: the diffusion objective, backbone evolution, conditioning, guidance,
   distillation, personalization, autoregressive generation.
2. **Membership.** Each paper is in the lines and sections where it *contributes*, not merely
   where it uses something (the placement checklist's "uses vs. contributes" test). Lines in a
   paper's `lines` field and lines whose `arc` lists the paper agree, or the difference is
   deliberate.
3. **Selection.** Each paper deserves its place. The owner's rule: a paper that is small, not
   from a strong venue, and cannot be placed cleanly is removed. "Strong" includes NeurIPS,
   ICML, ICLR, CVPR, ICCV, ECCV, TPAMI, TMLR and Nature/Science journals; for medical, also
   MICCAI, TMI, MedIA and Nature Medicine. Some arXiv-only work is kept:
   - technical reports for major systems (SD3, FLUX, Qwen-Image, Seedream, BAGEL);
   - papers with a clear citation record for their age;
   - recent (< 12 months) emerging work that passes the placement test, capped at tier
     `emerging` and re-examined after a year.
   A removed paper moves to `data/archive/` with its reason, never silently deleted.
4. **Facts.** Every explanation, number and mechanism matches the paper (checked by the
   correctness checklist against the fetched full text). Venue, year and orgs are right.
5. **Long-form text.** Line narratives, concept pages, transitions, problems and results are
   correct and sourced. These are what video scripts will draw on most.

## Who does what (D029, D007)

- **Opus (this session):** the checklists, the structural review, every decision to remove,
  merge or re-tier, adjudicating every finding before it is applied, and fixes to landmark and
  core entries and to long-form text, each from the fetched source (D004).
- **Haiku (`claude -p`, via `scripts/audit_papers.py`):** applies the correctness and placement
  checklists to each paper against its fetched full text, and writes findings only. It never
  edits.
- **Calibration:** on 10 landmark papers, run the same checks on Sonnet too. If Haiku misses
  real errors that Sonnet finds, landmark and core move to Sonnet.
- **Budget:** batches of about 10 papers. A usage-limit hit stops cleanly and the batch resumes
  later. The daily curation (1 paper) keeps running alongside.

## Phases

| # | Phase | Output | Model |
|---|---|---|---|
| 1 | **Inventory and metadata.** Pull venue, year, citation count and publication type for all 205 papers from Semantic Scholar (one batch request, arXiv ids only). Compare with the recorded venue; flag keep/skip candidates by the selection rule. | `docs/audit/inventory.csv`, `docs/audit/phase1.md` | script, then Opus |
| 2 | **Structure review.** Read every section, axis, line (definition, core bet, status, axis, arc), concept and transition. Check definitions, overlaps, axis assignments, scope conflicts (e.g. `line-agentic-generation` vs D005), and missing foundational lines for a teaching sequence. Decide merges, splits, renames, new lines; log as decisions. | `docs/audit/phase2-structure.md`, DECISIONS | Opus |
| 3 | **Placement of every paper.** Run the placement checklist (Haiku) on all papers against the post-phase-2 lines; Opus adjudicates; apply line, section and tier fixes; reconcile `lines` with arcs; apply the selection rule (archive). | `docs/audit/papers/*.json`, `phase3.md` | Haiku, then Opus |
| 4 | **Correctness of every explanation.** Correctness checklist (Haiku) against fetched full text, in order landmark → core → strong-followup → emerging. Opus adjudicates and fixes landmark/core; strong/emerging fixes go through re-curation (requeue keeps links, venue, status). | same files, `phase4.md` | Haiku (+Sonnet calibration), then Opus |
| 5 | **Long-form text.** 20 MDX pages, 35 line narratives, 39 concepts, 11 problems, 46 results, 3 transitions: each claim checked against its source. | `phase5.md` | Opus |
| 6 | **Teaching path.** Draft the order a viewer should meet the ideas (a YouTube syllabus) from the corrected structure, and list gaps where a needed foundational paper is missing. | `docs/audit/syllabus.md` | Opus |
| 7 | **Site check.** Build, validate, broken links, every page renders, graph consistent. | `phase7.md` | script |

Order of value: 1 and 2 first, because the structure decides how everything else is judged.

## Rules while auditing
- No explanatory change without the source fetched in the same session (D004).
- Every applied change is listed in LOG.md with its reason; structural ones also in DECISIONS.
- Commit and push after each completed step, so the site and the daily updater stay in sync.
