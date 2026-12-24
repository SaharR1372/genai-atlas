# Contributing

Thank you for helping to keep the atlas correct and useful.

- **A mistake:** use the [report form](https://github.com/SaharR1372/genai-atlas/issues/new?template=report-mistake.yml). A quote and a link to the paper section make it quick to fix.
- **A missing paper:** use the [suggestion form](https://github.com/SaharR1372/genai-atlas/issues/new?template=suggest-paper.yml). Suggested papers go through the same review as all others.
- **A change to data or code:** open a pull request.

## Rules for content

1. Every claim needs a source that you have read: the paper, or the maker's own page for a model. Give the section or table.
2. Copy numbers exactly, with their setting (dataset, resolution, guidance, training length).
3. Write for an engineer who is new to the subfield. Use short sentences and explain each term once.
4. Structured facts live in `data/` and long texts in `content/`. The fields are described in `schema/`.

## Before you open a pull request

Follow "Run it locally" in the [README](README.md), then check that these pass:

```bash
python scripts/validate.py
python -m pytest -q
cd site && npm run build
```
