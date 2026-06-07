# FieldCodex Setup

## Prerequisites

- Python 3.10+
- pip
- A Claude API key (or an active Claude Code session)

## Install dependencies

```bash
pip install -r requirements.txt
```

The only hard dependency is PyYAML. The default data feeds (Crossref, OpenAlex,
Semantic Scholar, arXiv, PatentsView) are free and need no API keys.

## Step 1: Define your domain

Edit **`config/focus.md`**. This is the core knob of the entire tool.

Each `## heading/` in this file maps to a node in your taxonomy. Under each
heading you set:

- **Priority** (float) -- higher values get more of the classification budget.
- **In scope / Out of scope** -- concrete boundaries so the classifier stays
  honest.
- **Routing rule** -- a one-line test to disambiguate sibling categories.

Leaf headings (no children) also drive auto-generated search feeds: write their
body as dense domain vocabulary (synonyms, product names, jargon) so the feed
generator builds good queries.

**Adding a research area = adding a heading here.** No `sources.yaml` edit
required.

## Step 2: Set up your taxonomy

Edit **`config/taxonomy.yaml`**. This defines the tree of valid `scope_path`
values. Every wiki page is filed under one of these paths.

Rules:
- Use kebab-case for node names.
- Leaf nodes are `{}`.
- Top-level roots should match the `##` headings in `focus.md`.

Example structure:
```yaml
materials-science:
  polymers:
    thermoplastics: {}
    thermosets: {}
  metals:
    alloys: {}
```

## Step 3: Configure sources

Edit **`config/sources.yaml`**. At minimum:

1. Set `apis.crossref.mailto` to a reachable email address (required for the
   Crossref polite pool).
2. Replace the example `feeds` entries with queries for your domain. Each feed
   needs a `query`, one or more `apis`, a `scope_path` hint, and an
   `expected_source_type`.
3. Fill in `trust_proxies.venue_whitelist` with the top journals/venues in your
   field. The pipeline fails loudly if this is empty.
4. Optionally add `competitors` entries for vendor/org web monitoring.

You do not need a feed for every taxonomy leaf -- any leaf heading in `focus.md`
without a hand-crafted feed gets an auto-generated one.

## Step 4: Rename the project (optional)

To rebrand from "FieldCodex" to your own name:

```bash
python tools/rename.py "Your Project Name"
```

This rewrites both the display name and slug across every text file and updates
`config/project.yaml`.

## Step 5: Validate

Run the full validation suite to check your config and wiki structure:

```bash
python agents/validate.py --level full --dir wiki --config-dir config
```

Fix any errors before proceeding. Common issues: scope_path mismatches between
`taxonomy.yaml` and `focus.md`, empty venue whitelist, missing mailto.

## Next steps

1. Run the Editor agent to discover and ingest sources for your domain.
2. Review staged candidates and promote them into the wiki.
3. The Wiki Agent will file research leads in `research/leads.yaml` for topics
   that need more data -- the Research Agent picks these up on its next sweep.
4. Iterate: expand `focus.md` headings as your coverage grows.
