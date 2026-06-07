# Overview Page Template

## Frontmatter

```yaml
---
title: "Overview: [Scope Node Name]"
id: "overview/<scope-slug>"        # e.g., overview/category-a-subcategory-1
type: overview
summary: ""                        # one-line summary of what this overview covers
last_updated: YYYY-MM-DD
meta:
  overview_scope: ""               # the scope_path node this summarizes
  scope_path: ""                   # same as overview_scope (required core field)
  schema_version: "1.1.0"
  focus_version: "1.0.0"
  project_id: ""
---
```

## Body

The overview is the user's primary reading layer for a scope_path node. It should
read like a research briefing written by a knowledgeable colleague -- not like a
database report. Update only when new sources materially shift the synthesis.

### Current state of knowledge
<!-- PURPOSE: Narrative synthesis across ALL entities and sources under this scope_path. Done well: synthesizes, not just indexes; identifies cross-cutting themes and patterns across entities (e.g., "all vendors claim X but only one provides data"). This is the primary value of the overview. -->

Narrative synthesis of what the wiki knows about this scope. Organized by theme,
not by source. Link to entity pages throughout. Write for a domain expert who
wants to understand the landscape in 2-3 minutes.

### Key threads
<!-- PURPOSE: Emerging directions and investigation priorities based on accumulated evidence. Done well: each thread is grounded in specific wiki evidence and actionable for guiding future ingestion. -->

What topics or questions are emerging from the sources? What directions seem
promising? This section guides future ingestion priorities.

### Coverage gaps
<!-- PURPOSE: Specific missing data, equipment, vendors, or topics with no wiki coverage under this scope_path. Done well: names concrete gaps ("no data on X in condition Y"), not vague requests ("more data needed"). -->

What's explicitly missing? Which equipment, vendors, processes, or data types
have no coverage yet? Be specific -- "no data on X in condition Y" not just
"more data needed."

### Open questions
<!-- PURPOSE: Unanswered questions raised by current evidence. Done well: each question is specific enough to become an Analysis entity if picked up. -->

Questions raised by the existing knowledge that aren't yet answered. These may
become Analysis entities if the user picks them up.

### Working hypotheses
<!-- PURPOSE: Tentative conclusions with confidence levels, updated as new sources arrive. Done well: each hypothesis states the evidence for and against, with a clear confidence marker. -->

Tentative conclusions that the evidence supports but hasn't confirmed. Mark
confidence level. Update as new sources arrive.

### Recent additions
<!-- PURPOSE: Last 10 ingested sources under this scope_path with key contributions. Done well: table is current, each entry has a meaningful one-line summary. -->

| Date | Source | Key contribution |
|------|--------|-----------------|
| ... | [Author et al. (YYYY)](../sources/slug.md) | one-line summary of what it added |

(Keep last 10 entries. Older entries are in log.md.)

### Entity index
<!-- PURPOSE: Complete index of entity pages under this scope_path. Done well: matches actual wiki pages, no stale entries, counts are accurate. -->

| Entity | Type | Sources | Last updated |
|--------|------|---------|--------------|
| [Entity Name](../type/slug.md) | type | count | date |

## Naming convention

Filename: `<scope-path-with-hyphens>.md`
Examples: `category-b-example-process.md`, `category-a-subcategory-1.md`

## Update rules

- Update the overview when a new source materially shifts the synthesis
- Do NOT update for trivial additions (one data point to an existing entity)
- The "Recent additions" table updates on every ingestion
- The "Entity index" table updates on every ingestion
- The narrative sections (Current state, Key threads, Hypotheses) update only
  when the synthesis changes meaningfully
