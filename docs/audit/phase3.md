# Phase 3: placement and selection of every paper (2026-12-11)

Haiku ran the placement checklist on all 205 papers (`docs/audit/papers/<id>.placement.json`),
given each paper's real venue, citations and arc membership. It returned 57 pass, 141 fix and
7 reject. Opus judged every finding; the applied decisions are in `scripts/audit_apply.py`
(TIERS, ARCHIVE, LINE_EDITS, SECTION_EDITS, ARC_DROPS) and summarized here.

## How the findings were judged
- **Tier** follows evidence, not reputation. `landmark` = changed what the field does; `core` = a
  newcomer to the line must know it. Under 12 months old with few citations caps at `emerging`
  unless it is a major system report (Qwen-Image 2.0 stays `core`). Medical papers are judged by
  the field's own citation scale and journals.
- **Lines**: the "uses or contributes" test applies to the method lines. **It does not apply to the
  medical lines**, which are deliberately grouped by the latent space a paper uses (the medical
  page is organized that way), so Haiku's suggestions to drop Ktena, MONAI and MedEdit from them
  were rejected.
- **Sections** are navigation. A paper may sit in a section whose story depends on it (DINOv2 in
  the representation section, as the encoder RAE generates in). Most of Haiku's 114 section
  findings applied a stricter "primary contribution only" rule meant for new drafts, and were not
  applied. Applied only where clearly wrong: InstantID and PuLID moved from editing to generation
  (identity-preserving generation, not editing).
- Haiku was wrong outright in places: it called volumetric CT/MRI "3D, out of scope" (D005 means
  3D generation), and some of its tier text argued for a downgrade while naming "landmark".

## Tier changes (59 papers)
- **→ core:** fluid-2024, jit-2025, ktena-2024, ominicontrol-2024, pixnerd-2025, qwen3vl-2025, sid2-2024
- **→ strong-followup:** biomedjourney-2023, diffchest-2024, dip-2026, edify-image-2024, editscore-2025, frd-2024, geneval2-2025, givt-2023, hunyuanimage3-2025, janus-pro-2025, kv-edit-2025, latent-forcing-2026, nextstep1-2025, no-vae-2025, nvlm-2024, omnigen2-2025, pcgm-2025, pixcell-2025, psvae-2025, radedit-2023, reg-2025, repa-spatial-2025, risebench-2025, scale-rae-2026, starflow-2025, synthrad-2024, vjepa2-2025
- **→ emerging:** causal-adapter-2025, didae-2026, drae-2026, genfirst-2026, hidream-o1-2026, hyperdit-2026, latent-diffusability-2026, llada-image-2026, lvrae-2026, mededit-2024, pae-2026, parallel-decoding-distill-2026, pixel-survey-2026, pixel-t2i-empirical-2026, registers-pixel-2026, resurrect-mar-2025, retinal-fm-latent-2026, rpiae-2026, ssg-2026, starflow2-2026, stream-2026, svg-t2i-2025, three-body-2026, tm-demystify-2025, tm-design-space-2025

Kept despite Haiku's suggestion: Kontext stays landmark (1,345 citations, the production-scale
in-context editor; the arXiv-only point ignores the system-report exemption); RoentGen and Chung &
Ye stay landmark by the medical yardstick; InstantID, InternVL3, SigLIP 2, ViT Registers, Emu2,
MONAI Generative, HDiT and Diff-SCM stay core (heavily used or foundational in their line).

## Archived (4) to `data/archive/papers/`, reason recorded in each file
- `tm-distill-2026`: Distils text-to-video models; video is out of scope (D005).
- `any-opd-2026`: A distillation method with both teacher and student at 20 steps; does not fit the natively-few-step line, and no distillation line exists yet. arXiv, 10 citations.
- `staindiffuser-2024`: arXiv only, 27 citations in 33 months; its own distribution metrics trail CycleGAN and Pix2Pix. Small, no strong venue (owner's rule).
- `pixsgr-2026`: arXiv only, 4 citations; its progressive expand design fits neither the single-stage pixel line nor the cascaded line cleanly (owner's rule).

Kept although Haiku said reject: V-JEPA 2 (1,404 citations; the atlas uses it for the argument
against pixel-prediction objectives; tier → strong-followup), dar-memorization (volumetric medical
is in scope), MedEdit (misfiled, not unfit), Chimera (a backbone paper; it waits for the backbone
line, with no line for now).

## Line membership and arcs
| Paper | Change | Reason |
|---|---|---|
| BLIP-2 | cross-attention arc role origin → challenge; + encoder-projector (precursor in its arc) | Abstract: a Q-Former *bridges* frozen encoder and frozen LLM; its arc note already called it "the other answer". Flamingo is the line's origin. |
| Janus | added to unified arc (improvement); Janus-Pro → scaling, note rewritten | Janus's abstract introduces decoupled visual encoding; Janus-Pro's says it adds training strategy, data and size. The atlas had credited Janus-Pro with Janus's idea. |
| Imagen | + cascaded-pixel, with arc entry (scaling) | The canonical text-to-image cascade (verified entry: 64→256→1024, frozen T5-XXL); it had no line. |
| MetaQuery | − encoder-projector (lines and arc) | A query bridge from a frozen MLLM to a diffusion decoder, not a VLM wiring choice. |
| Neon | − rl-alignment (lines and arc) | Self-training extrapolation, not reinforcement learning or preference alignment. |
| SiT | − vae-latent (lines and arc) | Its contribution is the interpolant objective (in the flow-matching arc), not the latent. |
| Self-Sample Guidance | − pixel-space (lines and arc) | A guidance method; keeps guidance-sampling. Trims the pixel arc. |
| PixelREPA | − representation-latent, + aligned-vae-latent | REPA-style alignment of a pixel generator's hidden states. |
| Parallel-decoding distillation, Chimera, LLaDA-Image | − misfiled line | distillation is not "natively few-step"; a backbone is not a latent choice; LLaDA-Image → unified |
| Chameleon, Emu3 | + discrete-tokens | Both are discrete-token next-token models. |
| SVG | + latent-hybrid | Its residual detail branch is that line's bet. |
| TokenFlow, LLaDA-Image | + unified-models | Unified tokenizer / unified framework. |
| EditScore, FRD, SynthRAD | + evaluation | Reward-model evaluation, a metric, a challenge benchmark. |
| GigaTok | + aligned-vae-latent | Semantic regularization of a tokenizer. |
| InternVL3 | + encoder-projector | ViT + MLP projector + LLM. |
| BiomedJourney | + editing-vae-latent | An instruction-trained editor. |
| SynDiff | + medical-pixel-space | Pixel-space adversarial diffusion for translation; it had no line. |
| Three-Body Scattering | + one-step-objectives | A native one-step objective; it had no line. |
| Register Guidance | + guidance-sampling | A guidance method. |

## Left for Phase 4 (needs full text)
Seedream 4 in the in-context editing arc; Resurrect-MAR's line; GenFirst, PAE, Latent
Diffusability and FlatDINO between the latent-hybrid / aligned / representation lines; SANA-Sprint
(a distillation paper in the natively-few-step arc); RF-Solver and Stable Flow across the two
editing lines.

## Gaps found here, added to the foundations list (phase2-structure.md, A)
RL alignment rests on two papers: Diffusion-DPO, DDPO and ImageReward are missing. The
encoder-projector arc is LLaVA, LLaVA-OneVision and BLIP-2. Distillation has no line (SANA-Sprint,
parallel-decoding distillation and the archived Any-OPD would live there). Backbones have no line
(Chimera, HiDream-I1, Lumina-Image 2.0).
