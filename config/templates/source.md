# Source Page Template

## Frontmatter

```yaml
---
title: "Full bibliographic title of the source"
id: ""                             # unique identifier: <slug> matching filename
type: source
source_type: paper | patent | datasheet | standard | book | report | webpage | competitor-news | competitor-talk | internal-report | internal-data | internal-deck
authors: []
publication_date: YYYY-MM-DD
journal: ""                        # if applicable
doi: ""                            # if applicable
tags: []                           # lowercase kebab-case keywords, no spaces (e.g. "your-primary-domain")
status: ingested                   # ingested | stub
aliases: ["Author YYYY -- Short Title"]  # short citation form
trust_level: high | medium | low
summary: ""                        # one-line summary of the source's contribution
relevance_score:
  topic_fit: 1                     # 1-3: alignment with focus.md
  data_density: 1                  # 1-3: concrete numbers / equations contributed
  novelty: 1                       # 1-3: shifts understanding vs. confirms existing
meta:
  scope_path: ""                   # primary taxonomy position
  secondary_scope_paths: []        # additional taxonomy paths (not freeform tags)
  raw_file: "raw/<filename>"       # path to immutable source file
  source_url: ""                   # origin URL; required for webpage sources
  retrieval_date: YYYY-MM-DD       # when the source was obtained
  date_ingested: YYYY-MM-DD
  freshness_relevance: durable | time-sensitive | ephemeral
  privacy: public | internal | restricted
  schema_version: "1.1.0"
  focus_version: "1.0.0"
  project_id: ""
---
```

## Body structure

### Raw document link (required, first line of body)

```
**Raw document:** [filename.pdf](raw/filename.pdf)
```

Place immediately after the closing `---` of frontmatter (before any callouts or
headings). The filename matches the `meta.raw_file` value. This gives readers a
single canonical place to open the full source file.

### Summary
<!-- PURPOSE: 3-5 paragraph narrative that lets a domain expert understand the source in 60 seconds. Done well: covers what, how, and why-it-matters; flags contradictions with existing wiki claims. -->

3-5 paragraphs. Write as a narrative research summary, not a mechanical extraction.
Cover: what this source is about, the experimental/analytical approach, and why it
matters in context of the existing wiki knowledge. Flag anything that contradicts
existing wiki claims. Written for a domain expert who wants to understand the source
in 60 seconds.

Reference specific sections, pages, figures, and tables of the raw file
(`raw/<filename>`) so the reader can locate claims in the original.

### Key data
<!-- PURPOSE: Quantitative results worth preserving -- tables, equations, correlations. Done well: includes units, conditions, and precise source location (figure/table/page number from the raw file). -->

Tables, equations, or quantitative results worth preserving. Use markdown tables
for structured data. Include units, conditions, and source location (figure/table
number, page).

### Key findings
<!-- PURPOSE: Substantive claims backed by specific evidence. Done well: each bullet is a concrete claim with data, not a vague summary. -->

Bullet list of the most important conclusions or contributions. Each bullet should
be a substantive claim, not a vague summary. Include the specific evidence or data
that supports it.

### Entities touched
<!-- PURPOSE: Traceability -- which entity pages were created or updated from this source. Done well: every entity page that changed has a link here, including overview pages. -->

List all entity pages that were created or updated as a result of this source.
Use standard markdown links: `[Entity Title](../type/slug.md)`.

Also add an **Overviews updated** subsection listing any overview pages updated during
this ingestion: `**Overviews updated:** [Overview Title](../overviews/slug.md), ...`

### Notes
<!-- PURPOSE: Human context and caveats. Done well: preserves ingestion context, flags limitations, notes reasons to be cautious about this source. -->

Preserve any human context provided during ingestion. Also note limitations,
caveats, or reasons to be cautious about this source.

## Stubs

For sources cited in the literature but not yet acquired:
- Set `status: stub`
- Omit `raw_file`
- Give a one-liner description in the body
- Close with: `> [!question] Not yet ingested -- cited by [X](../sources/slug.md). [What it likely covers.]`

## Naming convention

Filename: `<slug>.md` where slug is `authorYYYY-short-topic` for papers/books, or
`vendor-product-type` for datasheets/webpages.

Examples: `author2008-example-topic.md`, `vendor-a-product-datasheet.md`