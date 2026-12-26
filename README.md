<div align="center">

# Generative Vision Atlas

**A living map of modern generative vision: how the ideas connect, why the field moved, and what is still open.**

[**Open the atlas →**](https://saharr1372.github.io/genai-atlas/)

[![Deploy](https://github.com/SaharR1372/genai-atlas/actions/workflows/deploy.yml/badge.svg)](https://github.com/SaharR1372/genai-atlas/actions/workflows/deploy.yml)
![Papers](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fsaharr1372.github.io%2Fgenai-atlas%2Fstats.json&query=%24.papers&label=papers&color=3d5a99)
![Research lines](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fsaharr1372.github.io%2Fgenai-atlas%2Fstats.json&query=%24.lines&label=research%20lines&color=7a5cb8)
![Last paper added](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fsaharr1372.github.io%2Fgenai-atlas%2Fstats.json&query=%24.last_paper_added&label=last%20paper%20added&color=2f8f83)

<a href="https://saharr1372.github.io/genai-atlas/"><img src="docs/images/hero.png" alt="The atlas home page: every paper is a star placed by date and topic, with image generation split into five questions" width="900"></a>

</div>

---

Most reading lists answer *what was published*. This atlas answers *why*. Diffusion, flow matching,
autoregressive tokens, representation autoencoders, unified models: each paper is placed inside the
**research line** whose bet it shares, with its role in that line (origin, evidence, improvement,
challenge), and explained from its full text: what came before, the problem, the idea, the method,
what the evidence supports and what it does not.

Explanations are drafted by AI models from each paper's full text and checked against it by separate AI
reviewers before they appear. Mistakes are possible, so please [report them](https://github.com/SaharR1372/genai-atlas/issues/new?template=report-mistake.yml).

It covers image generation, editing, unified understanding-and-generation, vision foundation models,
vision-language models and medical imaging, from the foundations (VAE, DDPM, ViT) to papers from
this month.

## What you will find

| | |
|---|---|
| **Research lines** | Design bets, each told as a story: where it came from, the evidence, the improvements, who disagrees, what is unresolved. |
| **Papers** | Entries written from each paper's full text, each with what the evidence does and does not support. |
| **Concepts** | A glossary grouped by design question, with equations, what to read first, and the papers that use it. |
| **Learning paths** | Ordered reading routes, from *start here* to the open frontier. |
| **Models** | Current image models, open and closed: maker, abilities, size, licence and source. |
| **Open problems** | What the field has not solved, and which papers are attacking it. |
| **Benchmarks** | Reported numbers with their settings and confounds, so results are compared fairly. |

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

- **Design axes**: representation, objective, architecture, conditioning, training signal, inference, evaluation.
- **Topics**: the capability areas listed above, which cut across the axes.
- **Evolution**: research lines, transitions between them, and open problems.

More in [`docs/taxonomy.md`](docs/taxonomy.md).

## Contribute

Spotted a mistake, or a paper that belongs here?
[Report a mistake](https://github.com/SaharR1372/genai-atlas/issues/new?template=report-mistake.yml) ·
[Suggest a paper](https://github.com/SaharR1372/genai-atlas/issues/new?template=suggest-paper.yml).
For code and data changes, see [CONTRIBUTING.md](CONTRIBUTING.md).

Follow new papers on the [follow page](https://saharr1372.github.io/genai-atlas/follow/) or by [RSS](https://saharr1372.github.io/genai-atlas/feed.xml). If the atlas
is useful to you, a ⭐ helps others find it.

## Repository layout

```
data/        one YAML file per paper, research line, concept, problem, benchmark and result
schema/      JSON Schema for every entity type; data is validated before every build
content/     long-form explanations (MDX) for lines, concepts and transitions
site/        the Astro website
pipeline/    the daily update: discovery, curation, review, placement
scripts/     validation, graph build, fact-check and site-check tools
tests/       test suite (model calls are stubbed)
docs/        how the atlas is organized, and images
```

## Run it locally

You need Python 3.10 or newer and Node 22.12 or newer.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python scripts/validate.py                  # schema and referential checks
python -m pytest -q                         # tests

cd site && npm install && npm run dev       # builds the graph from data/ and serves the site
```

## How to cite

If the atlas helps your work, please cite the repository:

```bibtex
@misc{genai_atlas,
  title        = {Generative Vision Atlas},
  author       = {SaharR1372},
  howpublished = {\url{https://saharr1372.github.io/genai-atlas/}},
  note         = {Living research atlas of modern generative vision},
  year         = {2026}
}
```

## License

[MIT](LICENSE). Paper abstracts and quoted excerpts belong to their authors and keep their original terms.
