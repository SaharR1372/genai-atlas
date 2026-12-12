# Audit log

## Where we are
- **Phase:** 4 (correctness of every explanation against full text), starting.
- **Next step:** calibrate Haiku vs Sonnet on 10 landmark papers
  (`audit_papers.py --check correctness --tier landmark --max 10`, then the same ids with
  `--model sonnet`), compare, then run correctness by tier. Opus adjudicates every finding.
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
- **Phase 3 done** (`phase3.md`). Haiku placement on all 205: 57 pass / 141 fix / 7 reject. Opus
  applied 59 tier changes (tier inflation was real: 0–20-citation 2026 papers at `core`), archived
  4 (video, distillation without a home, two small arXiv papers), fixed 23 papers' lines and 4
  arcs. Corrected conceptual errors: BLIP-2 as origin of cross-attention-into-LLM (it is a bridge),
  Janus-Pro credited with Janus's decoupling idea, MetaQuery as a VLM wiring, Neon as RL. Rejected
  Haiku where its rule didn't fit (medical lines are grouped by latent space; sections are
  navigation). Validate OK, 52 tests.
