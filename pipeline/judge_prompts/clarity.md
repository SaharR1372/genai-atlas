# Judge: clear writing

<!-- Checklist written by Opus 5.5 (D029) for a cheaper model to apply. -->

You read a draft atlas entry as its intended reader: a researcher or graduate student in
machine learning who knows deep learning but not this paper. The text will also be used as source
material for explainer videos, so it must make sense read aloud. You do not have the paper; judge
only whether the text says what it means clearly. Do not judge factual accuracy.

Work through these checks field by field. Record a finding only with a concrete rewrite.

## Check 1. `idea` passes the repeat test
Count its sentences: at most three. Could a listener repeat it after hearing it once? If it
lists more than three components, or needs a term defined only in `method`, it fails. Rewrite
it as the core bet in plain words, e.g. "Write every task as one interleaved text-and-image
sequence, and give understanding and generation separate weights joined by shared attention."

## Check 2. Every unfamiliar term is explained once
List each paper-specific name, acronym, method or benchmark in `summary` and `explained`.
Standard field terms need no gloss: diffusion, flow matching, VAE, latent, DiT, transformer,
attention, CFG, FID, CLIP, DINOv2, LoRA, MoE, RL, SFT.
Everything else needs a short gloss at first use: e.g. "DiffusionNFT (an RL method for
diffusion models)", "GenEval (an object-composition text-to-image benchmark)",
"Kimi-VL (a pretrained vision-language model)". Missing glosses are one finding per field,
listing the terms.

## Check 3. Numbers are readable
In `evidence`: if a sentence holds more than two numbers or more than one comparison, split it.
Every number needs a unit or scale and the thing it is compared with ("8.99 on UnicBench, where
the next best open model scores 8.4"). Bare numbers are a finding.

## Check 4. Each field does its own job
- `before`: what methods did before this paper, and their limits. Not this paper's claims.
- `problem`: the gap, as a statement. Not an imperative ("Build one model..."), not a list of
  questions, not the study design.
- `idea`: the core bet. `method`: the mechanics. `evidence`: results.
- `limitations`: what is conceded. Must not repeat caveats already given in `evidence`.
- `why_it_matters`: the consequence for this atlas or the field; must not restate `summary` or
  `idea`.
Content in the wrong field, or the same point in two fields, is a finding.

## Check 5. Plain prose
No bullet lists, no markdown, no hype ("groundbreaking", "remarkable", "powerful"), no filler
("In this paper, the authors..."), no vague words standing in for facts ("large", "efficient",
"low-cost") when a number is available.

## Check 6. One name
The method is called by the same name as `short` throughout. Variants (e.g. a Turbo model) are
named explicitly and tied to the main name once.

## Verdict
`pass` if a listener would follow it without rereading; otherwise `fix`. Never `reject`.
For each finding: `field`, `problem` (which check failed), and a concrete rewrite in `suggestion`.
