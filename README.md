<div align="center">

# Generative Vision Atlas

**A living map of modern generative vision: how the ideas connect, why the field moved, and what is still open.**

[**Open the atlas →**](https://saharr1372.github.io/genai-atlas/)

[![Deploy](https://github.com/SaharR1372/genai-atlas/actions/workflows/deploy.yml/badge.svg)](https://github.com/SaharR1372/genai-atlas/actions/workflows/deploy.yml)
![Papers](https://img.shields.io/badge/papers-240%2B-3d5a99)
![Research lines](https://img.shields.io/badge/research%20lines-39-7a5cb8)
![Updated](https://img.shields.io/badge/updated-daily-2f8f83)

<a href="https://saharr1372.github.io/genai-atlas/"><img src="docs/images/hero.png" alt="The atlas home page: every paper is a star placed by date and topic, joined by its research lines" width="900"></a>

</div>

---

Most reading lists answer *what was published*. This atlas answers *why*. Diffusion, flow matching,
autoregressive tokens, representation autoencoders, unified models: each paper is placed inside the
**research line** whose bet it shares, with its role in that line (origin, evidence, improvement,
challenge), and explained from its full text: what came before, the problem, the idea, the method,
what the evidence supports and what it does not.

It covers image generation, editing, unified understanding-and-generation, vision foundation models,
vision-language models and medical imaging, from the foundations (VAE, DDPM, ViT) to papers from
this month.

## What you will find

| | |
|---|---|
| **Research lines** | 39 design bets, each told as a story: where it came from, the evidence, the improvements, who disagrees, what is unresolved. |
| **Papers** | 240+ entries written from each paper's full text, each with what the evidence does and does not support. |
| **Concepts** | A glossary grouped by design question, each with equations, what to read first, and the papers that use it. |
| **Learning paths** | Ordered reading routes, from *start here* to the open frontier. |
| **Open problems** | What the field has not solved, and which papers are attacking it. |
| **Benchmarks** | Reported numbers with their settings and confounds, so results are compared fairly. |
| **Notebooks** | Runnable notebooks on latents, guidance, editing and RAE, with outputs. |

<table>
<tr>
<td width="50%"><img src="docs/images/research-line.png" alt="A research line page"><br><sub>A research line: one design bet, its membership rule and its history.</sub></td>
<td width="50%"><img src="docs/images/paper.png" alt="A paper page"><br><sub>A paper: what it changes, explained from its full text.</sub></td>
</tr>
</table>

## How it is organized

The central idea is **follow the representation**. Objectives and architectures have largely
converged on flow-matching transformers; what now moves the field is which space a model generates
in (pixels, a VAE latent, discrete tokens, or a foundation model's features) and what is traded
away to get there. Every entry is placed on three layers:

- **Design axes**: representation, objective, architecture, conditioning, training signal, inference.
- **Topics**: the capability areas listed above, which cut across the axes.
- **Evolution**: research lines, transitions between them, and open problems.

More in [`docs/taxonomy.md`](docs/taxonomy.md).

## How it stays correct and current

Nothing is claimed about a paper unless it was read from the paper. A daily job finds new papers,
and every entry passes a review chain with two different model families before it is published:

```mermaid
flowchart LR
    A[arXiv and trending papers] --> B[Score and shortlist]
    B --> C[Draft from the full text<br/>Claude Sonnet]
    C --> D[Three judges<br/>correctness · clarity · placement]
    D --> E[Independent review<br/>GPT, two rounds]
    E --> F[Final approval<br/>Claude Opus]
    F --> G[Place in research lines<br/>same review chain]
    G --> H[Validate and deploy]
```

- Every claim cites the paper's own text; numbers are copied with their setting and baseline.
- A disputed entry is held, not published, until the disagreement is resolved against the paper.
- Once a week, every line, concept and narrative that changed is re-checked against its sources.
- Claims that circulated but did not survive a primary-source check are recorded in
  [`docs/refuted-claims.md`](docs/refuted-claims.md); the check records live in [`docs/audit/`](docs/audit/).

## Contribute

Spotted a mistake, or a paper that belongs here?
[Report a mistake](https://github.com/SaharR1372/genai-atlas/issues/new?template=report-mistake.yml) ·
[Suggest a paper](https://github.com/SaharR1372/genai-atlas/issues/new?template=suggest-paper.yml).
Suggestions go through the same review as everything else.

Follow new papers with the [RSS feed](https://saharr1372.github.io/genai-atlas/feed.xml). If the atlas
is useful to you, a ⭐ helps others find it.

## Repository layout

```
data/        one YAML file per paper, research line, concept, problem, benchmark and result
schema/      JSON Schema for every entity type; data is validated before every build
content/     long-form explanations (MDX) for lines, concepts and transitions
site/        the Astro website
pipeline/    the daily update: discovery, curation, review, placement
scripts/     validation, graph build, fact-check and site-check tools
notebooks/   runnable notebooks behind the Notebooks section
tests/       test suite (model calls are stubbed)
docs/        taxonomy, refuted claims, and fact-check records
```

## Run it locally

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python scripts/validate.py        # schema and referential checks
.venv/bin/python -m pytest -q               # tests

cd site && npm install && npm run dev       # builds the graph from data/ and serves the site
```
