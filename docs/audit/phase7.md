# Audit phase 7: the built site

Date: 2026-12-15. Reviewer: Claude Opus 5.5. Scope: the site as built from `data/` and `content/`,
the code that turns them into pages, and the prose written directly into page templates, which
Phase 5 (data and MDX text) did not cover.

## How it was checked

- Built locally (`site/`, `npm run build`, Node 22 via nvm, `python3` pointed at 3.12 for the
  prebuild graph step). 341 pages.
- New `scripts/check_site.py` crawls `site/dist`. For every internal `href`/`src` it checks that
  the file exists, that a `#fragment` names an id on the target page, and that root-absolute links
  carry the base path. It confirms that every paper, line and concept, and every transition with a
  narrative, has a page, and that every problem has an anchor on `/problems` (or `/medical` for
  medical problems). It reports render smells (`undefined`, `NaN`, `[object Object]`, `{{`) for
  reading in context. Exit 1 on any broken link or missing page.
- Graph: `graph.json` node counts against `data/`, dangling edges, papers in no line, papers that
  declare a line but sit in no arc.
- Page prose: about 5,600 words across 21 templates, read in full. Every number and factual claim
  was traced to a paper entry, a result, a benchmark note, a notebook output or a decision record.

## Findings and fixes

### Broken on the live site

| Finding | Cause | Fix |
|---|---|---|
| `/notebooks/*.html` (4) and `/runs/*.webp` (10) returned 404 | Both are gitignored outputs. They were rendered once on the GPU server (`notebooks/publish.sh`), and the deploy never made them | `scripts/build_static_assets.py` converts the committed, already-executed notebooks (no execution) and the committed run PNGs; `deploy.yml` runs it before the build |
| 5 links to `/problems/<id>` | Problems have no pages of their own; MDX used page-style links | `/problems#<id>` in `concepts/sequence-concat`, `transitions/pixels-to-representation-latents`, `transitions/text-conditioning-evolution` |
| 4 links to `/problems#medical-latent-transfer` | Medical problems are listed on `/medical`, not `/problems` | `problemHref()` in `lib/graph.ts` sends medical problems to `/medical#<id>`; medical problem cards now carry the id |

After the fixes: 0 broken links, 0 missing anchors, 0 entities without a page. The two remaining
render smells are real prose ("NaN loss", "the score is undefined in the ambient space").

### Wrong or unsupported prose in templates

| Page | Claim | Problem | Now |
|---|---|---|---|
| Home, Updates | "updated every 3 days"; "Nothing is added automatically" | Out of date since D026–D029: curation publishes one reviewed paper a day | Daily, with the actual review chain (draft, three judges, fact-check, final approval; disputed candidates are held) |
| Updates | Pipeline steps end "propose → verify → merge" | Omitted the drafting and review steps | Lists the real steps |
| Home | "Six design questions" | Seven axes since D030 (evaluation) | "Seven" |
| Compare | Same checkpoint "at 0.66, 0.67, and 0.82 … purely from differences in prompt rewriting and sampler settings. Treat gaps under roughly 0.05 as noise" | 0.67 not traceable; "purely" and the 0.05 threshold unsupported | FLUX.1-dev at 0.66 (HiDream-I1) vs 0.82 (BAGEL, Chimera, SVG-T2I with a rewriter), from the paper entries |
| Compare | Drifting "1.54 latent, 1.61 pixel, with everything else held fixed" | The runs differ in patch size, epochs and encoder fine-tuning (Drifting entry) | States the differences; still weak support for the latent being essential |
| Medical | "Nobody has tested whether an autoencoder trained on photographs preserves…" | Too broad: FRD and the retinal study give indirect evidence | "No paper in this atlas runs the direct, controlled test…" |
| Runs | "Counting fails … now a robust finding"; "Text rendering is genuinely solved"; "Two years ago … letter-shaped noise"; the other two papers "do not mention" counting | Drawn from one prompt and one seed per model; historical and about-the-papers claims unsupported | Observations, with the single-seed caveat and LLaDA's own reported 0.53 counting score |
| Footer / meta | "2023-2026" | The atlas now holds 2017–2022 foundational papers (Phase 6) | Adds "with the foundational papers it builds on" |
| Timeline | No era text for 2017–2020 | New foundational years | Era lines for 2017, 2019, 2020; 2021 adds ADM |

Checked and left as they are: RAEv2's 1.65 / 1.49 / 1.14 / 1.06 guidance spread (raev2-2026), the
guided-versus-unguided gap (results), the 1.0–2.0 gFID band, the RAE reconstruction-versus-generation
example, the notebooks' CLIP spread (0.1247 in the executed guidance notebook) and the A100
hardware, LLaDA's counting score, and the GenEval drift figure (GenEval 2).

### Graph

Node counts match `data/` for every type (232 papers, 39 lines, 39 concepts, 46 results, 11
problems, 4 systems, 4 benchmarks, 3 transitions, 1 path). No dangling edges.

Left for placement (not site faults):
- 7 papers belong to no line: chimera-2026, dar-memorization-2023, neon-2025,
  parallel-decoding-distill-2026, pico-banana-2025, refedit-2025, rubric-cepr-2026. They have pages
  and appear in their sections, but on no line page.
- 13 papers declare a line but sit in no arc (for example drae-2026, editscore-2025,
  vjepa2-2025, welm-image-2026). Line pages list them among the line's papers, but they have no
  role or note in its story.

## Result

The site builds and every internal link resolves. The live site's notebooks and run images are
fixed by the deploy change; this needs confirming after the push. The template prose now matches
the data and the current pipeline.
