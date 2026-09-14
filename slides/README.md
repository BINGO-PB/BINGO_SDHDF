# Slides

Presentation sources for the collaboration, written as [Marp](https://marp.app/)
Markdown (a plain `.md` with a YAML front matter and `---` slide separators —
diffable and reviewable like any other document).

| File | Content |
|---|---|
| `project-overview.md` | Project overview: why HDF5, SDHDF structure, the BINGO schema, application design, notebook walkthrough, observation parameters, database, `bingo_sdhdf_files` |

## Preview

**VS Code** — install the *Marp for VS Code* extension and open the file
(`Marp: Toggle Preview`, or the preview button in the editor toolbar).

**CLI** (no project dependency; needs Node.js):

```bash
npx --yes @marp-team/marp-cli@4 --preview slides/project-overview.md
```

## Export

```bash
# self-contained HTML (works offline — good for the telescope LAN)
npx --yes @marp-team/marp-cli@4 slides/project-overview.md \
    --output slides/project-overview.html --html

# PDF (needs a Chrome/Chromium install)
npx --yes @marp-team/marp-cli@4 slides/project-overview.md \
    --output slides/project-overview.pdf --pdf

# PPTX (editable, for people who want to tweak slides)
npx --yes @marp-team/marp-cli@4 slides/project-overview.md \
    --output slides/project-overview.pptx --pptx
```

Or use the `Makefile`-free one-liners above as-is; nothing in the repository
depends on Node.js — the deck is a standalone artifact.

## Conventions

- **English**, matching the repository's code and docs.
- Numbers quoted in the deck are verifiable in the repo: test counts come from
  `pytest --collect-only`, packaging from the CI `uv-build` matrix, schema
  values from `schemas/bingo_sdhdf_v1.0.json`.
- When the schema review outcomes are applied to the generator, **update the
  "Review outcomes" slide** — it currently marks several defaults as *under
  review* on purpose.
