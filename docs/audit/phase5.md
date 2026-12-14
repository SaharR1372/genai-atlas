# Phase 5: long-form text (2026-12-14)

Every one of the 146 text documents was checked against the corrected paper entries (phase 4) and,
where a claim needed it, the paper's full text. The documents are 35 lines (YAML plus MDX narrative),
3 transitions, 39 concepts, 11 problems, 1 path, 3 relation files, 4 systems, 46 benchmark results and 4 benchmark definitions.

## Method
1. **Check (Haiku, `pipeline/judge_prompts/text.md`):** seven checks. A claim contradicts the cited
   paper's entry; a number is wrong; a comparison is not matched; an overclaim ("first", "only",
   "every"); influence or history is wrong; a link is stale; a concept is described wrongly.
   Each finding is graded `error` or `nuance`. Results are checked against the paper's full text.
2. **Fix (Sonnet, `scripts/audit_text.py fix`):** returns exact old/new edits, given the full text
   of the papers the errors name. An edit applies only if its old text occurs once and the YAML
   still parses and validates. An edit the fixer rejects with a full-text quote goes to the
   re-check as verified.
3. **Re-check (Haiku):** up to two rounds. Written only when no error is left; otherwise the files
   are restored and the document is held for Opus.
4. **Opus:** resolved the 11 held documents by hand. Then read the word diff of every changed
   file, looking hardest at deletions.

## Totals
- 146 documents: **51** had no error; **81** corrected automatically; **14** resolved by Opus.
- 229 errors found in the first check; **451** edits applied; **62** proposed edits rejected by
  the fixer as supported by the paper's full text.

## What the Opus review changed in the automatic output
- **Affiliations wrongly deleted.** The checker saw each paper's summary but not its `orgs`
  field, so it removed true affiliation claims as unsupported. Restored from `orgs`: normalizing
  flows (all Apple), the medical foundation-model latent line (DEEPNOID; Oxford), and the
  pixel-space affiliation list. The checker now gets `orgs`.
- **Real links wrongly deleted.** `/compare` and `/notebooks/guidance.html` exist, but the
  checker's id list held only data entities. Restored, with the guidance-swing claim now
  attributed to RAEv2's own table. The checker now gets the site's page list.
- **A true section tag removed:** `online-rl` lost `editing`, but EditScore runs online RL for
  editing. Restored.
- **Broken YAML written.** When one edit broke a file's YAML, the fixer rejected that edit but
  still wrote the broken text. Four line files and one result were affected and repaired:
  two quoting errors, an invalid arc role, an unquoted colon, and text in the integer `nfe` field.
  The fixer now validates each edit alone, against both YAML and the schema.

## Held documents resolved by Opus
- **native-token-conditioning:** the sequence-length argument was wrong. Chameleon's 1,024 tokens
  are the same order as a latent DiT's sequence; the real cost is one forward pass per token.
- **query-bridge:** MetaQueries is the paper that named the pattern, not the first frozen-LLM
  generator (GILL came earlier).
- **cascaded-pixel:** SiD2's 0.08 gap is to the best latent number in its own Table 2, which is
  not step-matched. Its Appendix B.5 puts autoguided EDM-XXL near 1.2.
- **continuous-tokens:** Fluid wins among its four variants, not "at every scale"; Transfusion
  denoises patches in the shared transformer, with no per-token head.
- **in-context-editing:** ACE++'s main unit concatenates along channels, not along the sequence.
  OminiControl is the sequence-concatenation precursor.
- **latent-hybrid:** only DecQ has a matched win over RAE on both axes. PAE's comparison uses
  different guidance.
- **normalizing-flows:** exact likelihood holds for TarFlow. STARFlow trains with an ELBO and a
  frozen encoder, and its decoder is fine-tuned.
- **pixel-space:** EPG's "30% of compute" is wall-clock fine-tuning only, and excludes
  pre-training. The parameter range now reaches JiT-G's 2B.
- **representation-latent:** SVG trains a small residual encoder; RAE and SVG appeared in the
  same month, not "within days"; the Drifting 1.54/1.61 comparison is not controlled.
- **edit-region-preservation:** Kontext is scoped. It has no locality mechanism and measures
  only face similarity.
- **relation-conditioning:** Scale-RAE adopts MetaQuery's query scheme but fine-tunes the LLM,
  and uses a 2-layer MLP connector.

## Benchmarks (added at the end)
The four benchmark definitions were not in the first document list. Their notes cite no papers, so
Opus rewrote the three with errors from the atlas's own entries rather than letting the fixer guess:
- **GenEval:** "known to be unreliable" became the measured GenEval 2 drift. The unsourced 0.66/0.67
  scores and the 0.05 noise rule were removed; scores now carry a protocol caveat (SVG-T2I's 0.82
  for FLUX.1-dev uses a rewriter).
- **ImageNet gFID:** the reference statistics come from the training set (ADM suite), not the
  validation set.
- **ImageNet rFID:** "the central finding ... do not track each other" became "often do not track";
  rFID is a proxy, not a ceiling.
The re-check found no errors. Not covered by phase 5: prose written directly into the site pages
(home, compare, sections). It moves to phase 7.

## Per document
| document | errors found | edits applied | edits rejected | outcome |
|---|---|---|---|---|
| benchmark-dpg-bench | 0 | 0 | 0 | no errors |
| benchmark-geneval | 4 | Opus | 0 | resolved-by-opus |
| benchmark-imagenet256-gfid | 1 | Opus | 0 | resolved-by-opus |
| benchmark-imagenet256-rfid | 1 | Opus | 0 | resolved-by-opus |
| concept-cfg | 0 | 0 | 0 | no errors |
| concept-continuous-tokens | 0 | 0 | 0 | no errors |
| concept-deep-compression-latent | 0 | 0 | 0 | no errors |
| concept-diffusion-loss-ar | 0 | 0 | 0 | no errors |
| concept-diffusion-objective | 0 | 0 | 0 | no errors |
| concept-dit | 0 | 0 | 0 | no errors |
| concept-drifting | 0 | 0 | 0 | no errors |
| concept-flow-matching | 0 | 0 | 0 | no errors |
| concept-frozen-encoder | 0 | 0 | 0 | no errors |
| concept-gan | 0 | 0 | 0 | no errors |
| concept-hybrid-semantic-detail | 0 | 0 | 0 | no errors |
| concept-identity-preserving-conditioning | 0 | 0 | 0 | no errors |
| concept-mean-velocity | 0 | 0 | 0 | no errors |
| concept-mmdit | 0 | 0 | 0 | no errors |
| concept-multiscale-tokens | 0 | 0 | 0 | no errors |
| concept-next-scale-ar | 0 | 0 | 0 | no errors |
| concept-pixels | 0 | 0 | 0 | no errors |
| concept-representation-alignment | 0 | 0 | 0 | no errors |
| concept-semantic-latent | 0 | 0 | 0 | no errors |
| concept-transition-matching | 0 | 0 | 0 | no errors |
| concept-unet | 0 | 0 | 0 | no errors |
| concept-vqvae | 0 | 0 | 0 | no errors |
| line-line-editing-inversion | 0 | 0 | 0 | no errors |
| line-line-rl-alignment | 0 | 0 | 0 | no errors |
| problem-high-dim-latent-diffusion | 0 | 0 | 0 | no errors |
| problem-latent-prior-shape | 0 | 0 | 0 | no errors |
| problem-latent-vs-pixel-space | 0 | 0 | 0 | no errors |
| problem-medical-latent-transfer | 0 | 0 | 0 | no errors |
| problem-reconstruction-generation-dilemma | 0 | 0 | 0 | no errors |
| problem-semantic-latent-detail-loss | 0 | 0 | 0 | no errors |
| problem-transport-path-straightness | 0 | 0 | 0 | no errors |
| problem-vae-latent-semantics | 0 | 0 | 0 | no errors |
| result-res-driftrae-gfid | 0 | 0 | 0 | no errors |
| result-res-lumina2-dpg | 0 | 0 | 0 | no errors |
| result-res-lumina2-geneval | 0 | 0 | 0 | no errors |
| result-res-maetok-gfid-ng | 0 | 0 | 0 | no errors |
| result-res-maetok-rfid | 0 | 0 | 0 | no errors |
| result-res-mar-gfid-ng | 0 | 0 | 0 | no errors |
| result-res-qwenimage-dpg | 0 | 0 | 0 | no errors |
| result-res-qwenimage-geneval-rl | 0 | 0 | 0 | no errors |
| result-res-rae-rfid-dino | 0 | 0 | 0 | no errors |
| result-res-rae-rfid-mae | 0 | 0 | 0 | no errors |
| result-res-raev2-gfid-ng | 0 | 0 | 0 | no errors |
| result-res-sd3-geneval | 0 | 0 | 0 | no errors |
| result-res-sit-gfid | 0 | 0 | 0 | no errors |
| result-res-svg-rfid | 0 | 0 | 0 | no errors |
| result-res-svgt2i-dpg | 0 | 0 | 0 | no errors |
| system-gemini-image | 0 | 0 | 0 | no errors |
| system-gpt-image | 0 | 0 | 0 | no errors |
| transition-diffusion-to-flow-matching | 0 | 0 | 0 | no errors |
| concept-native-token-conditioning | 1 | 4 | 1 | resolved-by-opus |
| concept-query-bridge | 4 | 9 | 2 | resolved-by-opus |
| line-line-cascaded-pixel | 4 | 13 | 1 | resolved-by-opus |
| line-line-continuous-tokens | 4 | 10 | 1 | resolved-by-opus |
| line-line-in-context-editing | 4 | 5 | 1 | resolved-by-opus |
| line-line-latent-hybrid | 4 | 8 | 0 | resolved-by-opus |
| line-line-normalizing-flows | 1 | 4 | 0 | resolved-by-opus |
| line-line-pixel-space | 13 | 25 | 1 | resolved-by-opus |
| line-line-representation-latent | 8 | 16 | 0 | resolved-by-opus |
| problem-edit-region-preservation | 1 | 5 | 0 | resolved-by-opus |
| relation-conditioning | 2 | 2 | 4 | resolved-by-opus |
| concept-adaln-modulation | 2 | 2 | 0 | written |
| concept-adapter-conditioning | 3 | 5 | 1 | written |
| concept-clip-text-encoder | 1 | 3 | 0 | written |
| concept-cross-attention | 2 | 3 | 0 | written |
| concept-decoupled-cross-attention | 3 | 7 | 1 | written |
| concept-dit-dh | 2 | 2 | 0 | written |
| concept-interpolant-framework | 2 | 2 | 1 | written |
| concept-joint-attention | 1 | 4 | 1 | written |
| concept-normalizing-flow | 1 | 3 | 0 | written |
| concept-online-rl | 1 | 1 | 1 | written |
| concept-sequence-concat | 3 | 8 | 0 | written |
| concept-single-stream-dit | 1 | 2 | 3 | written |
| concept-t5-text-encoder | 2 | 5 | 0 | written |
| concept-vae-latent | 1 | 2 | 1 | written |
| concept-vlm-text-encoder | 3 | 4 | 0 | written |
| line-line-adapter-conditioning | 4 | 8 | 0 | written |
| line-line-agentic-generation | 3 | 8 | 0 | written |
| line-line-agglomerative | 1 | 3 | 0 | written |
| line-line-aligned-vae-latent | 1 | 4 | 0 | written |
| line-line-contrastive-language | 2 | 4 | 3 | written |
| line-line-cross-attention-vlm | 2 | 4 | 0 | written |
| line-line-discrete-tokens | 2 | 5 | 0 | written |
| line-line-editing-attention | 4 | 7 | 0 | written |
| line-line-editing-representation-latent | 2 | 6 | 1 | written |
| line-line-editing-unified | 3 | 6 | 1 | written |
| line-line-editing-vae-latent | 2 | 5 | 0 | written |
| line-line-encoder-projector | 4 | 8 | 2 | written |
| line-line-evaluation | 1 | 6 | 0 | written |
| line-line-flow-matching | 2 | 3 | 0 | written |
| line-line-guidance-sampling | 4 | 6 | 0 | written |
| line-line-medical-counterfactual | 4 | 11 | 0 | written |
| line-line-medical-domain-vae | 6 | 7 | 1 | written |
| line-line-medical-fm-latent | 1 | 6 | 0 | written |
| line-line-medical-pixel-space | 6 | 9 | 1 | written |
| line-line-medical-transfer-vae | 1 | 4 | 0 | written |
| line-line-native-resolution-vlm | 1 | 5 | 0 | written |
| line-line-one-step-objectives | 2 | 7 | 0 | written |
| line-line-self-distillation | 2 | 7 | 1 | written |
| line-line-transition-matching | 2 | 2 | 1 | written |
| line-line-unified-models | 1 | 5 | 0 | written |
| line-line-vae-latent | 2 | 7 | 1 | written |
| path-dit-to-rae-in-12-steps | 3 | 6 | 1 | written |
| problem-conditioning-mechanism-in-semantic-latent | 2 | 5 | 0 | written |
| problem-which-encoder-for-generation | 2 | 3 | 3 | written |
| relation-generation | 2 | 4 | 0 | written |
| relation-rae | 4 | 5 | 0 | written |
| result-res-dcae-rfid | 3 | 3 | 0 | written |
| result-res-dit-gfid | 1 | 4 | 0 | written |
| result-res-dit-gfid-ng | 1 | 2 | 0 | written |
| result-res-drifting-gfid | 3 | 4 | 0 | written |
| result-res-drifting-gfid-pixel | 1 | 3 | 2 | written |
| result-res-flatdino-gfid | 5 | 7 | 0 | written |
| result-res-imm-gfid | 3 | 5 | 1 | written |
| result-res-jit-gfid | 1 | 2 | 3 | written |
| result-res-maetok-gfid | 1 | 2 | 1 | written |
| result-res-mar-gfid | 2 | 2 | 1 | written |
| result-res-meanflow-gfid | 1 | 3 | 1 | written |
| result-res-pae-gfid | 5 | 6 | 0 | written |
| result-res-qwenimage-geneval | 1 | 2 | 1 | written |
| result-res-rae-gfid | 3 | 4 | 0 | written |
| result-res-rae-gfid-ng | 2 | 2 | 0 | written |
| result-res-raev2-gfid | 1 | 1 | 0 | written |
| result-res-repa-gfid | 1 | 2 | 1 | written |
| result-res-repa-gfid-ng | 2 | 3 | 0 | written |
| result-res-repae-gfid | 1 | 2 | 1 | written |
| result-res-repae-gfid-ng | 1 | 2 | 0 | written |
| result-res-scalerae-dpg | 1 | 4 | 0 | written |
| result-res-scalerae-geneval | 3 | 5 | 1 | written |
| result-res-sdvae-rfid | 2 | 0 | 3 | written |
| result-res-sit-gfid-ng | 2 | 4 | 0 | written |
| result-res-svg-gfid | 1 | 3 | 1 | written |
| result-res-svg-gfid-ng | 2 | 2 | 1 | written |
| result-res-svgt2i-geneval | 1 | 3 | 1 | written |
| result-res-var-gfid | 1 | 4 | 1 | written |
| result-res-vavae-gfid | 1 | 3 | 0 | written |
| result-res-vavae-gfid-ng | 1 | 4 | 0 | written |
| result-res-vavae-rfid | 2 | 3 | 0 | written |
| system-flux | 2 | 2 | 1 | written |
| system-krea-2 | 1 | 3 | 0 | written |
| transition-pixels-to-representation-latents | 4 | 9 | 1 | written |
| transition-text-conditioning-evolution | 8 | 11 | 4 | written |
