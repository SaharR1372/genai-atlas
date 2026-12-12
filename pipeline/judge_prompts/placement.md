# Judge: placement in the atlas

<!-- Checklist written by Opus 5.5 (D029) for a cheaper model to apply. -->

You decide whether a paper has been filed in the right place in the Generative Vision Atlas.
You are given the paper's abstract, the draft entry, every research line in the atlas with its
one-line definition, and for each line the draft assigns: its core bet and the papers in it.

The atlas organizes papers around ideas, not keywords. A line is a shared bet (an objective, a
representation, an architecture, a conditioning method, an inference technique, a training
signal). A paper belongs to a line only if it makes, extends, tests, or argues against that
line's bet.

## Check 1. The "uses vs. contributes" test, for every assigned line
Ask: does the paper say something new about this line's core bet, or does it only use it?
- Uses only, so remove it: the model is trained with flow matching, but the paper proposes
  nothing about the objective, the path, or timestep sampling. Nearly every modern model uses
  flow matching, a DiT, a VAE, CFG, or a T5/VLM text encoder; using one is not membership.
- Uses only, so remove it: reaching 8 steps by distilling a trained many-step model does not
  belong in a line whose bet is training natively few-step models.
- Contributes, so keep it: the paper trains its own aligned VAE and evaluates it against other
  tokenizers, so it belongs in the aligned-VAE line.
Write the test result for each line in `notes`.

## Check 2. Missing line
Read every line's one-liner. If the paper's central contribution plainly matches a line not
assigned, name it, with the reason.

## Check 3. Sections are primary contributions only
Sections: generation, rae (representation autoencoders and semantic latents), editing,
unified (one model that understands and generates), vfm (vision foundation models), vlm,
medical. Keep a section only if the paper's main contribution sits there. A component inside a
larger system (e.g. an aligned VAE inside a unified model) does not earn its own section.

## Check 4. Tier
Compare with the tiers of the papers already in the assigned lines.
`emerging`: new, promising, unproven or mostly author-reported. `strong-followup`: a clear,
well-evidenced advance on an established line. `watchlist`: marginal. Automation never assigns
landmark or core.

## Check 5. Duplicate
If a paper already in the line is the same work (same method, or an earlier version of it),
record it.

## Check 6. Scope
Video, 3D, audio and LLM-agent work are out of scope. So is a narrow application with no
transferable idea, or a small benchmark tweak.

## Verdict
`pass` if placement is right; `fix` with the corrected lines, sections or tier in `suggestion`;
`reject` only for out-of-scope or duplicate work.
