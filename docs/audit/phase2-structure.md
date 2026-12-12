# Phase 2: structure review (2026-12-11, Opus 5.5)

I read every line (definition, core bet, axis, status, arc), the axis and section definitions on
the site, and the paper list. Where a finding claims something about a paper, the paper's arXiv
abstract was fetched in this session (D004).

## Verdict on the overall design
The three-layer design holds up and is a good teaching frame: design axes (what you choose),
sections (what it's for), and lines (families of work, each defined by one bet). It needs three
kinds of repair:
1. A few lines on the wrong axis, or with a bet their own papers contradict (fixed below).
2. **Missing foundations.** The atlas begins in 2022–23 and assumes the viewer already knows
   diffusion. For a teaching series that is the largest gap (see "Not yet applied").
3. Tier inflation and arc bloat in recent, lightly cited work (Phase 1 flags; Phase 3).

## Applied
| Change | Why (source) |
|---|---|
| `line-unified-models`: rewrote `one_line` and `core_bet`. Was "should share parameters, and doing so makes both better." Now states the line's real question: how much to share, from everything (Chameleon, Emu3) through one transformer with two losses (Transfusion) to a language model joined to a separate generator (MetaQuery, BLIP3-o). | MetaQuery's abstract: "effective even when the MLLM backbone remains frozen". BLIP3-o uses a separate diffusion transformer. The old bet was contradicted by half the arc, and the line's own `weaknesses` already said so. |
| Added **Chameleon** (origin), **Transfusion** (hybrid) and **Emu3** (evidence) to that arc; Janus-Pro moved from origin to improvement. | All three already declared the line but were missing from its narrative. Chameleon (May 2024) predates Janus-Pro (Jan 2025). Notes written from the fetched abstracts. |
| **AIMv2** role in `line-contrastive-language`: improvement → **challenge**. | AIMv2 abstract: a decoder "autoregressively generates raw image patches and text tokens", and it "outperforms state-of-the-art contrastive models (e.g., CLIP, SigLIP)". It is a rival objective, not an improvement to contrastive learning. |
| `line-discrete-tokens` axis: objective → **representation**. | Its partner `line-continuous-tokens` is on representation; the contrast between the two is the token space, not the loss. |
| `line-cross-attention-vlm` axis: conditioning → **architecture**. | Its rival `line-encoder-projector` is on architecture; both answer "how is the VLM wired". |
| New axis value **evaluation**; `line-evaluation` moved there from inference. Site shows it as "How do you know it works?". | Benchmarks are not a sampling-time technique. `docs/taxonomy.md` already calls evaluation first-class but not a design choice; a separate group says so. |
| Site: the architecture axis question changed from "How are understanding and generation arranged?" to "How is the network built, and how are its parts arranged?" | The old wording excluded the backbone story (U-Net → DiT → MMDiT), which the axis page itself describes. |

Correction to my own earlier note: `line-agentic-generation` does **not** conflict with D005. D005
excludes only video, 3D and audio; agentic image generation is in scope.

## Found, not yet applied (each needs papers read first)
**A. Missing foundations, the top priority for a teaching series.** None of these papers is in
the atlas:
- *Diffusion objective* (no line exists): DDPM (2020), score-based SDEs (2021), DDIM (2021),
  improved DDPM (2021), EDM (2022), v-prediction / progressive distillation (2022). The
  flow-matching line defines itself against "reversing a stochastic noising process", which the
  atlas never explains.
- *Backbones* (no line; DiT currently sits in the VAE-latent line): ADM U-Net ("Diffusion beats
  GANs", which also introduced classifier guidance), U-ViT, DiT, MMDiT (SD3), single-stream
  (FLUX). Concepts `mmdit` and `single-stream-dit` exist without a line.
- *Few-step by distillation* (`line-one-step-objectives` excludes distillation by definition,
  so it has no home): progressive distillation, consistency models, LCM, adversarial diffusion
  distillation (SDXL-Turbo), DMD/DMD2, LADD.
- *Personalization*: Textual Inversion, DreamBooth (and LoRA fine-tuning). Identity adapters
  (InstantID, PuLID) are in the adapter line, without the work they answer.
- *Discrete-token history*: VQGAN, DALL-E, Parti, MaskGIT, MUSE, LlamaGen. The line's arc
  starts at VAR (2024), which is next-*scale* prediction, not the plain autoregression its own
  definition describes.
- *Text-to-image systems*: GLIDE, SDXL, PixArt-α, DALL-E 3 (recaptioning, the main
  training-signal result before RL), FLUX.1.
- *Others*: DINO v1 (the self-distillation line's real origin; its arc starts at MAE and
  DINOv2), DDIM inversion and null-text inversion (the editing-inversion line starts at
  RF-Inversion, 2024).

**B. Line definitions to check in Phase 3 against full text:**
- `line-aligned-vae-latent` mixes two different things: aligning the *generator's* hidden states
  (REPA, REG: a training signal) and aligning the *tokenizer's* latent (VA-VAE, MAETok, REPA-E: a
  representation). Viewers will confuse them. Either split it, or make the two variants explicit
  in its text.
- `line-continuous-tokens` is defined as "each token scored by a small diffusion head" (MAR).
  Transfusion, listed as an improvement, diffuses whole images inside one transformer instead.
- `line-editing-vae-latent` is really "editors trained on instruction triplets" (InstructPix2Pix
  → Kontext). Its name points at the latent, which isn't its defining choice.
- `line-pixel-space` has 16 papers in its arc, most from 2026 with fewer than 10 citations. The
  arc should keep the teaching spine; the rest stay as members without arc slots.
- `line-medical-fm-latent` rests on two papers, the origin with 0 citations: keep as `emerging`,
  or fold into a note until it has evidence.
- `line-guidance-sampling` names "stochasticity, step schedule" in its definition but contains
  no sampler paper (DDIM, DPM-Solver, the EDM sampler).

## Order from here
Phase 3 (placement and selection of the existing 205 papers) comes next, because it is cheap
(Haiku on abstracts) and its fixes decide which arcs the new foundation papers join. The
foundation additions (A) come after Phase 4, as a stage of their own: each needs a full-text
explanation, and landmark ones get Opus review.
