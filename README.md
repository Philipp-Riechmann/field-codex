# FieldCodex

A domain-agnostic research-wiki framework powered by Claude agents.

## What it is

FieldCodex is an opinionated framework for building a curated knowledge wiki in any technical domain. Four specialized Claude agents discover candidate sources, deep-read and extract structured knowledge, audit wiki quality, and maintain an interlinked wiki -- turning a stream of papers, patents, and datasheets into a living reference. You point it at a field by editing two config files; the agents and pipeline handle the rest.

## The four agents

| Agent | Role | Model |
|-------|------|-------|
| **Editor** | The sole human interface. Orchestrates ingestion, research sweeps, queries, and review cycles. Spawns the other agents and enforces budget/safety gates. | -- |
| **Research Agent** | Discovers candidate sources via scholarly and patent APIs, classifies each from its abstract and metadata, and produces a ranked manifest for human selection. Never opens a PDF -- stays cheap. | Haiku |
| **Wiki Agent** | Receives a source document and handoff metadata, extracts knowledge, plans pages, and writes/updates the wiki in a single continuous process (extract, plan, source page, entities, overviews). | Sonnet |
| **Reviewer** | Audits the wiki for structural correctness (26-check lint), source fidelity (blind back-extraction against the original), and cross-page coherence. Produces findings; never edits pages directly. | Sonnet |

## The research pipeline

The pipeline follows five steps, orchestrated by the Editor:

1. **Discover** -- `research.py` queries scholarly APIs (Crossref, OpenAlex, Semantic Scholar, arXiv), proxy-ranks results, and deduplicates against the existing wiki.
2. **Classify** -- The Research Agent scores each candidate from its abstract and metadata, assigns scope paths, and returns stage/drop decisions.
3. **Manifest** -- The script renders an HTML review page grouping candidates by topic with source links, so a human can inspect and override decisions.
4. **Stage** -- Open-access PDFs are downloaded into `inbox/candidates/` with `.meta.yaml` sidecars; paywalled sources are flagged for manual pickup.
5. **Update queue** -- Staged candidates are merged into a prioritized ingestion queue, ranked by relevance, priority, and topic saturation.

Staged sources then flow into the **ingestion** pipeline (extract, plan, write, validate, review) to become wiki pages.

## Quick start

```bash
git clone https://github.com/<your-org>/field-codex.git
cd field-codex
pip install -r requirements.txt

# 1. Define your domain -- this is the core knob
#    Edit config/focus.md with your scope headings and priorities

# 2. Set your classification tree
#    Edit config/taxonomy.yaml to match your focus.md headings

# 3. Add your contact email for the scholarly API polite pool
#    Edit config/sources.yaml -> apis.crossref.mailto

# See SETUP.md for full onboarding
```

## Project structure

```
agents/           # Agent prompts (*.md) and pipeline scripts (*.py)
config/           # Domain configuration (focus, taxonomy, sources, schema, templates)
docs/             # Reference documentation (handoff format, review methodology)
inbox/            # Staging area for candidate sources awaiting ingestion
research/         # Research leads, drop cache, and sweep artifacts
tools/            # Utilities (rename, etc.)
wiki/             # The output -- your interlinked knowledge wiki
```

## Configuration

The main configuration files:

- **`config/focus.md`** -- The core knob. Each heading defines a scope area with priority and in/out-of-scope prose. Adding a heading here is all it takes to add a new research area.
- **`config/taxonomy.yaml`** -- The scope-path tree. Wiki folder structure mirrors this tree; the pipeline validates all scope paths against it.
- **`config/sources.yaml`** -- Feed queries, API settings, budget knobs (sweep cadence, candidate caps, page thresholds), and trust proxies.
- **`config/schema.yaml`** -- Field definitions for wiki page frontmatter.
- **`config/templates/`** -- Page templates per entity type.

## Rebranding

FieldCodex uses two canonical tokens (`FieldCodex` display name, `field-codex` slug) consistently across the repo. To rebrand:

```bash
python tools/rename.py "Your New Name"
```

This rewrites both tokens across every text file and updates `config/project.yaml`.

## License

Apache-2.0. See [LICENSE](LICENSE) for details.
