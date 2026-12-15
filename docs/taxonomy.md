# Why the atlas is organized this way

The atlas does not list papers. It places each one in three layers, because a paper is three
different kinds of thing at once: a set of design choices, a contribution to an area, and a step in
a history.

- **Layer A: design axes.** Representation · objective · architecture · conditioning and control ·
  training signal · inference. Every system is a point in this space, and the field moves when one
  axis becomes the binding constraint.
- **Layer B: sections.** Image generation · representation-space generation · editing · unified
  understanding and generation · vision foundation models · vision-language models · medical
  imaging. These are capability areas, and they cut across the axes.
- **Layer C: evolution.** Research lines (one explicit design bet each, with its origin, evidence,
  improvements, challengers and what is still open), transitions (why the field moved and what it
  cost), and open problems (where it is going).

Capabilities (what a system is for) and history (how it got there) are different kinds of thing
from design choices, so they get their own layers instead of being mixed into one list. Evaluation
is not an axis, but it is first-class through benchmark, result and metric entries.

The central organizing idea is **follow the representation**: objectives and architectures have
largely converged on flow-matching transformers, and what now moves the field is which latent space
a model generates in, and what is traded away to get there.
