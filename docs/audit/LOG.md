# Audit log

## Where we are
- **All seven phases are done** (2026-12-15). Reports: `phase1.md` … `phase7.md`.
- **Left over (placement, not correctness):** 7 papers in no line and 13 that declare a line but sit
  in no arc (`phase7.md`); Phase 3 items (Seedream 4, Resurrect-MAR, GenFirst, PAE, Latent
  Diffusability, FlatDINO, SANA-Sprint, RF-Solver, Stable Flow); the JUICE held sentence.
- **Re-run after big changes:** `python3 scripts/check_site.py` after a site build;
  `scripts/audit_text.py check --ids …` on changed lines or narratives.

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
- **Phase 4 calibration (2026-12-12).** Correctness checklist on 14 landmark papers with both
  Haiku and Sonnet. They found essentially the same errors, concept errors included, so Haiku
  runs the rest. Every one of the 14 entries had real errors. Worst: flow matching has wrong FIDs
  (5.25 vs paper 5.02; 14.00 vs 14.45; 21.52 vs 20.9), NFE counts and a "540,000-iteration
  baseline" not in the paper, and calls unconditional models class-conditional. CFG says guidance
  "reproduces an implicit classifier gradient" (the paper says it is not in general such a
  gradient) and "no setting improves both" (its Table 1 shows one). BLIP-2 compares in-domain
  against overall NoCaps. Hit the 5-hour usage limit once mid-run; resumed after reset.
  Adjudication rule: "why it matters" influence claims (e.g. DiT → SD3) are kept when a later
  atlas paper supports them, labelled as the atlas's view.
- Fix step built (`scripts/audit_fix.py`, driver `scripts/audit_run.sh`): Sonnet revises from full
  text + findings, Haiku re-checks and grades each finding `error` or `nuance`; written once no
  error remains, else left for Opus. Trial: flow matching and CFG. All 11 flow-matching errors
  fixed (FIDs now match Table 1, invented NFE/baseline numbers removed, models correctly
  unconditional); CFG's concept error fixed ("inspired by... not in general the gradient of any
  classifier"). Opus accepted both with small edits and wrote them. Lesson: each re-check finds
  new, milder points, so the gate is severity, not a count.
- **2026-12-12, landmark tier partly fixed.** All 35 landmarks checked; 17 fixed before the usage
  limit stopped the run (Sonnet fixed 133 findings, rejected 4). 14 written automatically, 3 held
  with one error each, resolved by Opus: Autoguidance claimed "publicly available networks" for the
  64x64 record, which its own Appendix B contradicts (fixed); Kontext attributed "explicit masks" to
  inpainting tools the paper doesn't describe that way (fixed); DINOv2's influence sentence is
  atlas commentary naming atlas papers (kept, per the adjudication rule). Spot-checked DiT: the
  "every diffusion model used a U-Net" absolute was softened, and `idea` now states the paper's
  claim instead of listing steps. Remaining: 16 landmarks, then core and below.
- **2026-12-12.** Landmark tier done (35/35 checked and fixed). Opus resolved 7 held papers:
  TarFlow (claimed 128x128 FID 5.03 was "within range" of baselines at 1.94–3.52; described
  sampling as one pass per block, when it is sequential over every token) and BAGEL (left out
  that MoT has ~2x the parameters at equal FLOPs, an unsupported claim about other papers, and a
  misattributed finding), both fixed. LDM, Rectified Flow, REPA, MAE and unCLIP had only labelled
  "In this atlas" influence sentences flagged; kept per the rule, which is now written into the
  re-check instructions so they stop being flagged. Core tier in progress.
- Health check 2026-12-12: the 09:00 updater run had failed with "Operation not permitted"
  (macOS blocks launchd from ~/Documents). Fixed with a launcher in ~/.local/bin that runs
  living_update.sh from the updater's own clone; tested via launchctl kickstart.
- Health check 2026-12-12 (afternoon): the launcher fix works (run finished "ok" via launchd), but
  the run re-curated WeLM-Image, already published, because a stale candidate copy on main came
  back on every run. Fixed in 2c7721b (queue drops published arXiv ids; data/monitor replaced
  wholesale). The review chain itself was substantive: judges 8/22/3 findings, GPT round 1 found
  3 real errors (reversed loss weights, an invented "single run"), round 2 held on one sentence.
- **2026-12-12 evening.** Core tier: 16 of 66 fixed before the next usage limit (resets 15:50 PT).
  Opus resolved 4 held: DINOv3 called the Gram teacher "frozen" (it is refreshed every 10k
  iterations); Emu3.5 said DiDA "applies to all image generation" (scoped to what was evaluated);
  Fluid said the paper "does not measure" how the discrete/continuous gap scales (Fig. 6 does), and
  its evidence field had leaked checklist wording ("On the two atlas checks: (A)..."), rewritten;
  Diff-SCM's later-paper cross-reference was kept and marked as later work.
- **2026-12-12 night.** Core tier: 30 of 66 fixed so far (limit again; resets 20:50 PT). Opus
  resolved 7 held: Janus Stage I also trains the image head; IMM's convergence result holds only
  under the paper's idealized assumptions; MagicBrush misattributed "narrow domain" to EditBench;
  PixelFlow's 8x8 kickoff is tokens, not pixels; PixNerd overstated "no loss of detail"; ImgEdit
  pinned general pipeline criticisms on named datasets; Plug-and-Play stated an example negative
  prompt as the setting used.
- **2026-12-13 early.** Core tier complete (66/66). Strong-followup started. Opus resolved 4 held:
  simple diffusion trains the U-Net with an epsilon loss (not "v-prediction throughout"); SiT's
  score singularity is numerical, not analytic, and its DiT comparison is matched in architecture
  but the paper calls the sampler comparison not apples-to-apples; T2I-Adapter's three sizes were
  not each used for every condition; Transition Matching's speed table is on a prompt subset with a
  different setting.
- **2026-12-13 morning.** Strong-followup: 24 of 59 fixed. Opus resolved 5 held: GIVT (wrong beta
  for the Large models, rejection sampling per mixture component, a false "atlas note"),
  HunyuanImage 3.0 (the 5B training set includes added datasets, not only filtered ones),
  ICE-Bench (metric critique misattributed to named datasets), ICEdit (GPT score is not
  instruction-following only), Neon (unsupported "open web" premise). The 09:00 updater ran
  unattended via launchd and published Rubric-CEPR; deploy succeeded.
- **2026-12-13 afternoon.** Strong-followup: 31 of 59 fixed. Opus resolved 6 held: SANA-Sprint's
  headline compares its 1-step result with FLUX-schnell's 4-step one (now stated); STARFlow's
  objective is an ELBO, with exact likelihood only for the flow prior; PuLID stage 2 also keeps
  the diffusion loss; RADIO token merging is inference-time, not training; PS-VAE's "96c
  underperforms" holds on two metrics, not GenEval; Pico-Banana's "no real-photo dataset" claim
  contradicted its own table.
- **2026-12-13 evening.** Strong-followup complete (59/59); emerging checked, fixes started.
  Opus resolved 6 held: LV-RAE compared against a baseline in a different setting (matched gap is
  2.38 dB, not 1.44); DRAE also fine-tunes the encoder, unlike RAE; Masked-Bit generated only up to
  2^64 codes and BAR-B/2 is not a smaller model; UniEval's problem and CV claim restated as the
  paper gives them; VFM-VAE's "never updated" encoder conflicts with its own Table 18 (now said);
  C-RADIOv4's ADE20k figure is a linear-probe score.
- **2026-12-14 early.** Emerging: 17 of 42 fixed. Opus resolved 7 held. Three compared against an
  unmatched baseline: Rectified-CFG++ (15 vs 28 steps; matched CFG is 114.94), Register Guidance
  (originally reported JiT FIDs instead of the fine-tuned CFG control), retinal FM (baseline
  was latent diffusion scored by URFound only). Mechanism fixes: parallel-decoding heads cover the
  whole grid; SVG-T2I's 3M set is for fine-tuning, not pretraining; Three-Body's condition is an
  MSE identity at lambda=1; TM design space's Dense row is itself the lowest D-TM row.
- **2026-12-14. Phase 4 complete.** Last 25 emerging papers fixed; watchlist empty. The four
  medical journal papers without arXiv ids got their preprint ids (confirmed by title) and were
  checked and fixed; Ktena's summary wrongly called histopathology fairness "demographic" (it is
  across hospitals). Totals: 1819 findings fixed, 43 rejected, 52 papers resolved by Opus.
- **Phase 5 started 2026-12-14.** `scripts/audit_text.py` (checklist `pipeline/judge_prompts/text.md`):
  142 documents (35 lines, 39 concepts, 11 problems, 3 transitions, 46 results, path, systems,
  relations). Haiku checks each document's claims against the corrected entries of the papers it
  cites; results are checked against the paper's full text. Sonnet fixes with exact edits, given
  the full text of the papers the findings name, so a true claim an entry is silent on is kept
  with a quote instead of deleted; Haiku re-checks; files are restored unless no error remains.
  Lesson from the trial: the first version matched papers by id only, missed "SD3", and deleted
  SD3's real MM-DiT-vs-cross-attention ablation; reverted, and papers are now matched by name.
  Transitions done: RAE/SVG transition fixed (RAE's width requirement is on the diffusion
  transformer, not the decoder; DiT^DH is a head, not a decoder; SVG trains a residual encoder);
  text-conditioning transition fixed (Qwen-Image credits text rendering to data, HunyuanImage 3.0
  and Janus-Pro are not pure native-token models, SD3 ablation scoped to CC12M).
- **Next step:** `PHASE=5 scripts/audit_run.sh` (resumable), then Opus reviews every diff.
- **2026-12-14 afternoon.** Phase 5 check done for all 142 documents: 92 have at least one error
  (223 errors in total; 31 of 46 results, 33 of 35 lines, 17 of 39 concepts). Fix stopped after
  3 lines (adapter-conditioning, agentic-generation, aligned-vae-latent; Opus reviewed the diffs:
  removed "first"/"overwhelmingly" absolutes, scoped OminiControl's mixed spatial results, REPA's
  17.5x stated as iterations without guidance). Stopped on the **weekly** Claude limit, which
  resets 2026-12-17 23:00 PT. The daily updater hit the same limit and stopped cleanly.
- **Next step:** after the reset, `PHASE=5 scripts/audit_run.sh` (resumes the fix), then Opus
  reviews every diff and commits.
- **2026-12-14 evening.** Phase 5 finished. After the re-login the fix ran through all
  documents: 81 corrected automatically, 11 held. Opus resolved the 11 by hand and read the word
  diff of every changed file. The review found four systematic faults in the automatic output, all
  repaired and fixed in `scripts/audit_text.py`:
  (1) true affiliation claims deleted, because the checker never saw `orgs`;
  (2) real links (`/compare`, the guidance notebook) deleted, because site pages were missing from
  the id list;
  (3) broken YAML written when an edit failed to parse, in 5 files; the fixer now validates each
  edit alone against YAML and schema;
  (4) `online-rl` lost its true `editing` tag.
  The 4 benchmark definitions were added at the end; Opus rewrote 3 of them. Validate OK; 62 tests
  pass.
- **2026-12-14 night.** Phase 6 started. Syllabus: 27 episodes in 5 parts, written to
  `teaching/` (the user's decision, D031: teaching material never goes on the site). Each of
  the 30 foundational arXiv ids was checked against the arXiv API. A curation flag lets pre-2023
  papers through the review chain with every other rule unchanged. All 6 papers that finished
  were held by GPT's second review on precision points. Opus resolved them with
  `scripts/publish_held.py`, which appends Opus's edits and reasons to the curation log; the logs
  are copied to `docs/audit/foundational/`. Points that would need text Opus could not ground
  were dropped, not added.

### 2026-12-15 · Phase 6 done (Opus 5.5)
- The last 13 foundational papers ran on 2026-12-15 (GPT available again). All 13 were held after
  two GPT rounds on precision points (scope of a claim, a missing qualifier, a number without
  its protocol). Opus applied each remaining point against the paper text with
  `scripts/publish_held.py`; edits and reasons are in `docs/audit/foundational/<candidate>.json`.
  The same was done earlier for SDEdit, VQ-VAE, MaskGIT, Null-text and DMD. 30 of 30 published.
- Venues from Semantic Scholar; Progressive Distillation's (ICLR 2022) from its arXiv comment.
  LlamaGen and LCM stay arXiv preprints. Tiers set by Opus: landmark for VQ-VAE, VQGAN, DDPM,
  DDIM, score SDE, ADM, EDM, DreamBooth, Consistency Models; strong-followup for U-ViT and LADD;
  core for the rest.
- New lines: denoising diffusion (objective; NCSN, DDPM, DDIM, score SDE, ADM, EDM), diffusion
  backbones (architecture; ADM, U-ViT, DiT, SDXL, PixArt-α), distillation (inference;
  progressive distillation, consistency models, LCM, ADD, DMD, LADD, SANA-Sprint), personalization
  (conditioning; Textual Inversion, DreamBooth, InstantID, PuLID).
- Placed in existing lines: VQ-VAE, VQGAN, MaskGIT, Parti, MUSE, LlamaGen in discrete-tokens
  (since moved to 2020-12); DINO as origin of self-distillation; DDIM, SDEdit, Null-text as
  precursors in editing-inversion; ImageReward, DDPO, Diffusion-DPO in rl-alignment (since
  2023-04) and ImageReward in evaluation; SDXL in vae-latent; ADM and GLIDE in guidance-sampling.
- Text check (Haiku) on the 12 new or changed lines: 5 errors, all fixed by Opus (distillation's
  bet did not fit DMD or consistency training; rl-alignment's definition did not fit
  Diffusion-DPO; LDM "negligible quality cost" contradicted by its FID; MAE was not a precursor
  of DINO; CFG vs GLIDE order). Re-check: 2 false positives and 1 reorder, resolved by Opus
  (`docs/audit/text/*.fix.json`). Validate OK, 69 tests, site builds.

### 2026-12-15 · Phase 7 done (Opus 5.5)
- Built the site locally (341 pages) and added `scripts/check_site.py` (links, anchors, base path,
  pages per entity, render smells).
- Live-site bugs: the four notebooks and ten run images were 404 because their gitignored outputs
  were only ever made on the GPU server. `scripts/build_static_assets.py` now renders them in the
  deploy. Five MDX links to `/problems/<id>` fixed to anchors, and medical problem links now go to
  `/medical#<id>`.
- Template prose: the home and updates pages still described the old pipeline (every three days,
  nothing added automatically). Fixed, along with "six" design questions, two overstated
  `/compare` claims, the medical page's "nobody has tested", over-generalized single-seed findings
  on `/runs`, the 2023-2026 footer and missing timeline eras. Details in `phase7.md`.
- Graph consistent with the data. Placement leftovers are listed in `phase7.md`.

