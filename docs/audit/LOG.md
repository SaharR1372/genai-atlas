# Audit log

## Where we are
- **Phase:** 2 (structure review), starting.
- **Next step:** read every section, axis, line, concept and transition; write
  `docs/audit/phase2-structure.md` with findings and decisions.
- **Blocked on:** nothing.

## Entries (newest last)

### 2026-12-11 · Session 13 (Opus 5.5)
- Plan written (`docs/audit/PLAN.md`). Initial observations to examine in Phase 2:
  `line-agentic-generation` may conflict with D005 (LLM-agent work out of scope); `line-evaluation`
  is on the `inference` axis though evaluation is not an axis (taxonomy.md); `line-discrete-tokens`
  is on `objective` though it's a representation choice; no line for the diffusion objective
  (DDPM/score/EDM), backbone evolution (U-Net → DiT → MMDiT) or personalization.
- Venue data: 179 of 205 papers recorded as arXiv preprints, including well-known conference
  papers. The venue field can't drive the selection rule until Phase 1 corrects it.
- **Phase 1 done.** `scripts/audit_inventory.py` pulled Semantic Scholar metadata for all 205
  papers (`inventory.csv`). 90 venues corrected from arXiv to the real venue (spot-checked: DiT
  ICCV, LDM CVPR, SD3 ICML, REPA ICLR, VAR NeurIPS...). Flags for Phase 3 in `phase1.md`: 19
  `landmark`/`core` papers without a strong venue and under 30 citations a year (e.g. STREAM, 0
  citations, tier core), and 4 archive candidates under the owner's rule. Caveat: 2 medical
  journal papers (FRD, MedIA) show as not-strong only because the S2 abbreviation wasn't
  matched; judge medical with the field's yardstick.
