# Audit log

## Where we are
- **Phase:** 3 (placement and selection of every paper), starting.
- **Next step:** placement audit running (`python3 scripts/audit_papers.py --check placement`,
  resumable: it skips papers that already have `docs/audit/papers/<id>.placement.json`). When all
  205 are done, Opus adjudicates the findings into `phase3.md` and applies them.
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
- **Phase 2 done** (`phase2-structure.md`). Applied: unified-models bet rewritten (contradicted
  by MetaQuery/BLIP3-o) and Chameleon/Transfusion/Emu3 added to its arc; AIMv2 role improvement →
  challenge (its abstract says it beats contrastive models); discrete-tokens → representation
  axis; cross-attention-vlm → architecture axis; new `evaluation` axis for line-evaluation; site
  architecture question widened. Validate OK, 52 tests, site builds. Biggest gap found: no
  foundations (DDPM, score SDE, DDIM, EDM, ADM U-Net, consistency/distillation, DreamBooth,
  VQGAN/MaskGIT/Parti, SDXL, DALL-E 3, DINO v1...). Planned as a stage after Phase 4.
- `scripts/audit_papers.py` built: runs a judge checklist on existing papers (Haiku by default),
  given each paper's real venue, citations and arc membership; findings only. Trial on 3 papers
  was substantive (STREAM core → emerging; DiT wrongly in the `rae` section). It can also be
  wrong: for AIMv2 it called "CLIP ~40B" an error, which may be samples seen and not dataset
  size. Every finding gets adjudicated against the paper before anything is applied.
