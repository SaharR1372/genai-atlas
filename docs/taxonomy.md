# Why the atlas is organized this way

The atlas does not list papers. It places each one in three layers, because a paper is three
different kinds of thing at once: a set of design choices, a contribution to an area, and a step in
a history.

- **Layer A: design axes.** Representation · objective · architecture · conditioning and control ·
  training signal · inference · evaluation. Every system is a point in this space, and the field
  moves when one axis becomes the binding constraint.
- **Layer B: topics.** Image generation · choosing the latent space · image editing · unified
  understanding and generation · vision foundation models · vision-language models · medical
  imaging. These are capability areas, and they cut across the axes.
- **Layer C: evolution.** Research lines (one explicit design bet each, with its origin, evidence,
  improvements, challengers and what is still open), transitions (why the field moved and what it
  cost), and open problems (where it is going).

Capabilities (what a system is for) and history (how it got there) are different kinds of thing
from design choices, so they get their own layers instead of being mixed into one list. Evaluation
is the seventh axis: how anyone knows a design choice worked.

## Research lines

- **Start date.** A line starts on the date of its first `origin` paper. Earlier work appears as
  `precursor` papers and stays visible in the timeline. One exception: a paper that already uses the
  origin's idea can be dated before it, when the idea was public before the origin's arXiv paper.
  GLIDE (December 2021) is `evidence` for classifier-free guidance, which was shown at a 2021
  workshop and posted on arXiv in July 2022.
- **Status.** Dominant: what most current systems use. Ascendant: gaining ground. Contested: strong
  evidence on both sides. Emerging: new, few papers so far. Superseded: mostly replaced by a later
  approach.
- **Competing lines.** The relation goes both ways: if one line lists another as a competing answer,
  the other lists it too.
- **Order.** Inside each role, papers are sorted by date.
- **What is still open.** Every active line says what is not settled. It links an open problem, or,
  when no problem page fits, its story ends with a section called "What is still open".

The central organizing idea is **follow the representation**: objectives and architectures have
largely converged on flow-matching transformers, and what now moves the field is which latent space
a model generates in, and what is traded away to get there.
