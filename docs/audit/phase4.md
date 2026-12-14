# Phase 4: correctness of every explanation (2026-12-12 to 2026-12-14)

Every one of the 202 papers was checked against its fetched full text (arXiv HTML or PDF) and
corrected. The checker raised findings on every one of them; none passed unchanged.

## Method
1. **Check (Haiku):** the Opus-written correctness checklist (`pipeline/judge_prompts/correctness.md`)
   against the full text; findings only. Calibration on 14 landmarks: Sonnet found essentially the
   same errors, so Haiku ran the rest.
2. **Fix (Sonnet, `scripts/audit_fix.py`):** revises `summary` and `explained` from the full text and
   the findings, changing only what they require, and marks each finding fixed or rejected.
3. **Re-check (Haiku):** grades what remains `error` or `nuance`. Written only when no error is
   left (up to two rounds); otherwise held for Opus.
4. **Opus:** resolved every held paper by hand against the finding and the paper text, and
   spot-checked one automatically written landmark (DiT); the other written entries rely on the
   re-check. Tier, lines, sections, venue and links were never touched.

## Totals
- Findings fixed: **1819**; findings rejected by the reviser as not supported by the paper: **43**.
- Written automatically: **150**; held and resolved by Opus: **52**.
- By tier: landmark 35, core 66, strong-followup 59, emerging 42.
- Four medical journal papers (Ktena, Singla, StylEx-med, DiffChest) had no arXiv id; their arXiv
  preprints were found through Semantic Scholar, confirmed by title, and added. The check used the
  preprint text, which may differ in detail from the journal version.

## What kinds of error were common
- **Numbers from the wrong row or setting:** FIDs copied from a different model, step count or
  table (flow matching's FIDs; SANA-Sprint's 1-step result against FLUX-schnell's 4-step).
- **Unmatched baselines presented as fair comparisons** (Rectified-CFG++, Register Guidance,
  LV-RAE, retinal FM, TarFlow at 128px).
- **Mechanism errors:** trained vs frozen (BLIP-2, Janus stage I, DRAE, VFM-VAE), conditional vs
  unconditional (flow matching), the wrong objective (simple diffusion, STARFlow, PuLID stage 2).
- **Concept errors that matter for teaching:** CFG described as an implicit classifier gradient
  (the paper says it is not one in general).
- **Overclaiming:** "no prior work", "every diffusion model used a U-Net", "applies to all image
  generation", unsupported claims about later adoption.
- **Leaked checklist wording** in one entry (Fluid); none elsewhere after a scan.

## Rules adopted
- "In this atlas, ..." sentences in `why_it_matters` that name later atlas papers are the atlas's
  own cross-references and are allowed; the re-check prompt says so.
- Gate on severity, not a count: each re-check finds new, milder points.

## Per paper
| tier | paper | fixed | rejected | rounds | resolved by |
|---|---|---|---|---|---|
| landmark | autoguidance-2024 | 8 | 0 | 2 | Opus |
| landmark | blip2-2023 | 8 | 0 | 1 | auto |
| landmark | cdm-2021 | 8 | 0 | 1 | auto |
| landmark | cfg-2022 | 6 | 0 | 2 | Opus |
| landmark | chameleon-2024 | 9 | 0 | 1 | auto |
| landmark | chung-ye-2021 | 5 | 0 | 1 | auto |
| landmark | clip-2021 | 5 | 0 | 1 | auto |
| landmark | controlnet-2023 | 13 | 1 | 2 | auto |
| landmark | dinov2-2023 | 8 | 0 | 2 | Opus |
| landmark | dit-2023 | 13 | 1 | 1 | auto |
| landmark | drifting-2026 | 7 | 1 | 1 | auto |
| landmark | dscm-2020 | 8 | 0 | 1 | auto |
| landmark | flamingo-2022 | 11 | 1 | 1 | auto |
| landmark | flow-matching-2023 | 11 | 0 | 2 | Opus |
| landmark | imagen-2022 | 9 | 0 | 1 | auto |
| landmark | instructpix2pix-2022 | 7 | 0 | 1 | auto |
| landmark | ip-adapter-2023 | 5 | 0 | 1 | auto |
| landmark | kontext-2025 | 9 | 0 | 2 | Opus |
| landmark | ldm-2022 | 10 | 0 | 2 | Opus |
| landmark | llava-2023 | 9 | 0 | 1 | auto |
| landmark | mae-2021 | 8 | 1 | 2 | Opus |
| landmark | mar-2024 | 6 | 0 | 1 | auto |
| landmark | meanflow-2025 | 10 | 0 | 1 | auto |
| landmark | prompt-to-prompt-2022 | 7 | 1 | 2 | auto |
| landmark | rae-2025 | 6 | 0 | 1 | auto |
| landmark | re-imagen-2022 | 8 | 0 | 2 | auto |
| landmark | rectified-flow-2023 | 6 | 0 | 2 | Opus |
| landmark | repa-2024 | 8 | 2 | 2 | Opus |
| landmark | ribeiro-2023 | 10 | 0 | 2 | auto |
| landmark | roentgen-2022 | 6 | 1 | 2 | auto |
| landmark | sd3-2024 | 10 | 0 | 2 | auto |
| landmark | tarflow-2024 | 11 | 0 | 2 | Opus |
| landmark | transfusion-2024 | 8 | 0 | 1 | auto |
| landmark | unclip-2022 | 7 | 0 | 2 | Opus |
| landmark | var-2024 | 7 | 0 | 1 | auto |
| core | apg-2024 | 7 | 0 | 1 | auto |
| core | bagel-2025 | 14 | 0 | 2 | Opus |
| core | blip3o-2025 | 9 | 0 | 2 | auto |
| core | cfgpp-2024 | 10 | 0 | 1 | auto |
| core | dar-memorization-2023 | 12 | 0 | 1 | auto |
| core | diff-scm-2022 | 7 | 0 | 2 | Opus |
| core | diffusionnft-2025 | 12 | 0 | 2 | auto |
| core | dinov3-2025 | 9 | 1 | 2 | Opus |
| core | emu-edit-2023 | 11 | 0 | 2 | auto |
| core | emu2-2024 | 9 | 0 | 2 | auto |
| core | emu3-2024 | 8 | 1 | 1 | auto |
| core | emu35-2025 | 11 | 0 | 2 | Opus |
| core | flow-grpo-2025 | 9 | 0 | 2 | auto |
| core | fluid-2024 | 9 | 0 | 2 | Opus |
| core | genartist-2024 | 9 | 0 | 1 | auto |
| core | guidance-interval-2024 | 5 | 1 | 2 | auto |
| core | hdit-2024 | 7 | 0 | 1 | auto |
| core | idea2img-2023 | 9 | 0 | 2 | auto |
| core | ijepa-2023 | 6 | 0 | 1 | auto |
| core | imgedit-2025 | 13 | 0 | 2 | Opus |
| core | imm-2025 | 9 | 0 | 2 | Opus |
| core | instantid-2024 | 5 | 0 | 1 | auto |
| core | internvl3-2025 | 8 | 1 | 1 | auto |
| core | jalal-2021 | 11 | 1 | 2 | auto |
| core | janus-2024 | 7 | 0 | 2 | Opus |
| core | jit-2025 | 8 | 0 | 1 | auto |
| core | ktena-2024 | 9 | 0 | 2 | Opus |
| core | llava-onevision-2024 | 10 | 0 | 1 | auto |
| core | maetok-2025 | 11 | 0 | 2 | auto |
| core | magicbrush-2023 | 8 | 2 | 2 | Opus |
| core | maisi-2024 | 11 | 1 | 1 | auto |
| core | masactrl-2023 | 7 | 0 | 2 | auto |
| core | metaquery-2025 | 8 | 0 | 2 | auto |
| core | monai-gen-2023 | 7 | 0 | 1 | auto |
| core | ominicontrol-2024 | 17 | 0 | 1 | auto |
| core | perception-encoder-2025 | 12 | 1 | 2 | auto |
| core | pinaya-2022 | 5 | 0 | 1 | auto |
| core | pixeldit-2026 | 12 | 0 | 1 | auto |
| core | pixelflow-2025 | 8 | 0 | 2 | Opus |
| core | pixnerd-2025 | 10 | 1 | 2 | Opus |
| core | plug-and-play-2022 | 7 | 0 | 2 | Opus |
| core | qwen-image-2-2026 | 7 | 0 | 1 | auto |
| core | qwen-image-2025 | 11 | 0 | 1 | auto |
| core | qwen25vl-2025 | 6 | 0 | 1 | auto |
| core | qwen2vl-2024 | 4 | 1 | 1 | auto |
| core | qwen3vl-2025 | 8 | 0 | 1 | auto |
| core | radio-2023 | 12 | 0 | 2 | auto |
| core | registers-2023 | 9 | 0 | 1 | auto |
| core | repae-2025 | 6 | 1 | 1 | auto |
| core | rf-inversion-2024 | 9 | 1 | 1 | auto |
| core | rf-solver-2024 | 10 | 0 | 2 | auto |
| core | seedream4-2025 | 9 | 0 | 2 | auto |
| core | shortcut-2024 | 8 | 0 | 1 | auto |
| core | showo2-2025 | 10 | 0 | 2 | auto |
| core | sid2-2024 | 7 | 0 | 1 | auto |
| core | siglip-2023 | 9 | 0 | 2 | auto |
| core | siglip2-2025 | 9 | 1 | 2 | auto |
| core | simple-diffusion-2023 | 11 | 0 | 2 | Opus |
| core | singla-2022 | 10 | 0 | 1 | auto |
| core | sit-2024 | 8 | 1 | 2 | Opus |
| core | step1x-edit-2025 | 10 | 0 | 1 | auto |
| core | svg-2025 | 10 | 0 | 1 | auto |
| core | syndiff-2022 | 10 | 0 | 2 | auto |
| core | t2i-adapter-2023 | 5 | 0 | 2 | Opus |
| core | transition-matching-2025 | 10 | 0 | 2 | Opus |
| core | vavae-2025 | 7 | 0 | 1 | auto |
| strong-followup | acepp-2025 | 8 | 1 | 2 | auto |
| strong-followup | aimv2-2024 | 8 | 0 | 1 | auto |
| strong-followup | biomedjourney-2023 | 12 | 1 | 1 | auto |
| strong-followup | dcae-2024 | 9 | 0 | 1 | auto |
| strong-followup | decq-2026 | 10 | 0 | 1 | auto |
| strong-followup | diffchest-2024 | 16 | 1 | 2 | auto |
| strong-followup | dip-2026 | 9 | 0 | 2 | auto |
| strong-followup | distilling-rae-2026 | 11 | 0 | 2 | auto |
| strong-followup | edify-image-2024 | 9 | 0 | 2 | auto |
| strong-followup | editscore-2025 | 13 | 0 | 2 | auto |
| strong-followup | fireflow-2024 | 9 | 0 | 1 | auto |
| strong-followup | flatdino-2026 | 10 | 1 | 1 | auto |
| strong-followup | frd-2024 | 9 | 0 | 2 | auto |
| strong-followup | geneval2-2025 | 11 | 0 | 1 | auto |
| strong-followup | gigatok-2025 | 7 | 0 | 1 | auto |
| strong-followup | givt-2023 | 15 | 0 | 2 | Opus |
| strong-followup | glass-flows-2025 | 8 | 0 | 1 | auto |
| strong-followup | hidream-2025 | 7 | 0 | 1 | auto |
| strong-followup | hunyuanimage3-2025 | 7 | 0 | 2 | Opus |
| strong-followup | icebench-2025 | 10 | 0 | 2 | Opus |
| strong-followup | icedit-2025 | 9 | 0 | 2 | Opus |
| strong-followup | janus-pro-2025 | 8 | 0 | 1 | auto |
| strong-followup | krisbench-2025 | 7 | 0 | 1 | auto |
| strong-followup | kv-edit-2025 | 8 | 0 | 1 | auto |
| strong-followup | latent-forcing-2026 | 10 | 1 | 1 | auto |
| strong-followup | lumina2-2025 | 12 | 0 | 1 | auto |
| strong-followup | neon-2025 | 5 | 0 | 2 | Opus |
| strong-followup | nextstep1-2025 | 9 | 0 | 2 | auto |
| strong-followup | no-vae-2025 | 10 | 1 | 2 | auto |
| strong-followup | nvlm-2024 | 11 | 0 | 2 | auto |
| strong-followup | omnigen2-2025 | 22 | 0 | 2 | auto |
| strong-followup | otter-2023 | 10 | 0 | 1 | auto |
| strong-followup | pcgm-2025 | 12 | 0 | 2 | auto |
| strong-followup | pico-banana-2025 | 8 | 0 | 2 | Opus |
| strong-followup | pixcell-2025 | 10 | 0 | 2 | auto |
| strong-followup | pixel-meanflow-2026 | 8 | 1 | 2 | auto |
| strong-followup | pixelrepa-2026 | 8 | 0 | 1 | auto |
| strong-followup | psvae-2025 | 12 | 0 | 2 | Opus |
| strong-followup | pulid-2024 | 12 | 0 | 2 | Opus |
| strong-followup | radedit-2023 | 9 | 1 | 2 | auto |
| strong-followup | radiov25-2024 | 12 | 1 | 2 | Opus |
| strong-followup | raev2-2026 | 7 | 0 | 1 | auto |
| strong-followup | reg-2025 | 10 | 2 | 1 | auto |
| strong-followup | repa-spatial-2025 | 9 | 0 | 2 | auto |
| strong-followup | risebench-2025 | 12 | 0 | 1 | auto |
| strong-followup | sana-sprint-2025 | 8 | 0 | 2 | Opus |
| strong-followup | scale-rae-2026 | 6 | 1 | 1 | auto |
| strong-followup | shortcut-cf-2023 | 8 | 0 | 1 | auto |
| strong-followup | stable-flow-2024 | 9 | 0 | 2 | auto |
| strong-followup | starflow-2025 | 9 | 0 | 2 | Opus |
| strong-followup | stylex-med-2024 | 7 | 0 | 1 | auto |
| strong-followup | synthrad-2024 | 9 | 0 | 2 | auto |
| strong-followup | theia-2024 | 11 | 0 | 1 | auto |
| strong-followup | tokenflow-2024 | 8 | 1 | 1 | auto |
| strong-followup | unic-2024 | 13 | 0 | 1 | auto |
| strong-followup | unieval-2025 | 7 | 0 | 2 | Opus |
| strong-followup | vfmvae-2025 | 12 | 0 | 2 | Opus |
| strong-followup | vjepa2-2025 | 11 | 1 | 2 | auto |
| strong-followup | webssl-2025 | 8 | 0 | 1 | auto |
| emerging | agentic-visual-generation-2026 | 6 | 0 | 1 | auto |
| emerging | causal-adapter-2025 | 10 | 1 | 1 | auto |
| emerging | chimera-2026 | 11 | 0 | 1 | auto |
| emerging | contextbias-2026 | 7 | 0 | 1 | auto |
| emerging | cradiov4-2026 | 7 | 0 | 2 | Opus |
| emerging | crossflow-2026 | 8 | 0 | 1 | auto |
| emerging | didae-2026 | 9 | 0 | 2 | auto |
| emerging | drae-2026 | 7 | 0 | 2 | Opus |
| emerging | genfirst-2026 | 7 | 0 | 2 | auto |
| emerging | hidream-o1-2026 | 11 | 0 | 1 | auto |
| emerging | hyperdit-2026 | 10 | 0 | 1 | auto |
| emerging | latent-diffusability-2026 | 9 | 0 | 2 | auto |
| emerging | llada-image-2026 | 8 | 0 | 1 | auto |
| emerging | lvrae-2026 | 9 | 0 | 2 | Opus |
| emerging | masked-bit-2026 | 6 | 0 | 2 | Opus |
| emerging | mededit-2024 | 10 | 0 | 1 | auto |
| emerging | mosaik-2026 | 7 | 0 | 1 | auto |
| emerging | obsop-2026 | 7 | 0 | 1 | auto |
| emerging | pae-2026 | 7 | 0 | 2 | auto |
| emerging | parallel-decoding-distill-2026 | 12 | 0 | 2 | Opus |
| emerging | pixel-ar-pra-2026 | 7 | 0 | 1 | auto |
| emerging | pixel-survey-2026 | 4 | 0 | 1 | auto |
| emerging | pixel-t2i-empirical-2026 | 12 | 0 | 1 | auto |
| emerging | rectified-cfg-2025 | 15 | 0 | 2 | Opus |
| emerging | refedit-2025 | 10 | 0 | 2 | auto |
| emerging | registers-pixel-2026 | 9 | 0 | 2 | Opus |
| emerging | resurrect-mar-2025 | 10 | 0 | 2 | auto |
| emerging | retinal-fm-latent-2026 | 7 | 1 | 2 | Opus |
| emerging | rpiae-2026 | 10 | 0 | 2 | auto |
| emerging | rubric-cepr-2026 | 5 | 0 | 2 | auto |
| emerging | searchgen-2026 | 12 | 1 | 2 | auto |
| emerging | second-order-drifting-2026 | 17 | 0 | 2 | auto |
| emerging | ssg-2026 | 7 | 1 | 1 | auto |
| emerging | starflow2-2026 | 9 | 0 | 1 | auto |
| emerging | stream-2026 | 14 | 0 | 1 | auto |
| emerging | svg-t2i-2025 | 8 | 0 | 2 | Opus |
| emerging | three-body-2026 | 9 | 1 | 2 | Opus |
| emerging | tm-demystify-2025 | 9 | 0 | 2 | auto |
| emerging | tm-design-space-2025 | 4 | 0 | 2 | Opus |
| emerging | tokenizer-post-training-2025 | 7 | 0 | 1 | auto |
| emerging | unispace-2026 | 9 | 0 | 2 | auto |
| emerging | welm-image-2026 | 5 | 0 | 1 | auto |
