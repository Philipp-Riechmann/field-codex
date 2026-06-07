# General Overview Page Template

## Frontmatter

```yaml
---
title: "Wiki Overview"
id: "overview/general"
type: general_overview
aliases: ["Wiki Overview"]
summary: ""                        # one-line summary of what this wiki covers
last_updated: YYYY-MM-DD
meta:
  overview_scope: general
  scope_path: "general"
  schema_version: "1.1.0"
  focus_version: "1.0.0"
  project_id: ""
---
```

## Body

The general overview is the top-level wiki entry point. It provides structural
and thematic context across all taxonomy categories.

### Wiki state snapshot
<!-- PURPOSE: Brief structural summary per top-level taxonomy category (page counts, source counts) PLUS thematic trend summary from the most recent Tier B Reviewer pass. Done well: structural numbers are accurate and current; thematic trends section reflects the latest Tier B review and identifies cross-category patterns. The structural summary updates with each ingestion; the thematic trends section updates monthly via Tier B. -->

#### Structural summary

| Category | Entity pages | Sources | Last updated |
|----------|-------------|---------|--------------|
| ... | ... | ... | ... |

#### Thematic trends

*(Updated by Tier B Reviewer — last review: YYYY-MM-DD)*

Cross-category patterns, emerging themes, and shifts in the knowledge base
identified during the most recent Tier B review pass.

### Latest changes
<!-- PURPOSE: Changelog for the most recent published version (git merge to main). Done well: lists sources added, entity pages created/updated, overviews modified — keyed to the published version, not individual ingestions. -->

**Version: YYYY-MM-DD**

- **Sources added:** ...
- **Entity pages created:** ...
- **Entity pages updated:** ...
- **Overviews modified:** ...

### Category overviews
<!-- PURPOSE: Navigation links to all category-level overview pages with one-line descriptions. Done well: every category overview page is linked, descriptions are current and meaningful. -->

| Category | Overview page | Description |
|----------|--------------|-------------|
| ... | [Overview Name](slug.md) | one-line description |

### Previous changes
<!-- PURPOSE: Archive of all previous changelogs in reverse chronological order. Done well: each entry keeps the same format as "Latest changes" and is clearly separated. -->

---

**Version: YYYY-MM-DD**

- **Sources added:** ...
- **Entity pages created:** ...
- **Entity pages updated:** ...
- **Overviews modified:** ...

## Naming convention

This file is always named `general-overview.md` and lives at `wiki/general-overview.md`.
There is only one instance per wiki.
