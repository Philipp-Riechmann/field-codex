# Analysis Page Template

## Frontmatter

```yaml
---
title: "Analysis Title"
id: ""                             # unique identifier: <slug> matching filename
type: analysis
date: YYYY-MM-DD
question: "The specific research question this analysis answers"
requested_by: ""                   # project page or "ad-hoc"
tags: []                           # lowercase kebab-case keywords, no spaces (e.g. "your-primary-domain")
summary: ""                        # one-line answer to the question
meta:
  scope_path: ""                   # primary taxonomy position
  secondary_scope_paths: []        # additional taxonomy paths (not freeform tags)
  schema_version: "1.1.0"
  focus_version: "1.0.0"
  project_id: ""
---
```

## Body

The synthesized answer to the question. Write as a research briefing -- not a
database query result. Structure depends on the question type:

**Comparison questions** -> use tables with source citations per cell
**How/why questions** -> use narrative with inline `[\[N\]](#^ref-N)` citations
  (see conventions.md "Entity page citation format")
**Data aggregation** -> use tables collecting values across multiple sources
**Decision questions** -> use pros/cons or decision matrix format

### Answer
<!-- PURPOSE: Core answer to the research question, substantive and cited. Done well: every claim cites a source; the answer is specific, not hedged into uselessness. -->

The core answer. Be specific and substantive. Cite sources for every claim.

### Supporting evidence
<!-- PURPOSE: Data, tables, or reasoning that supports the answer. Done well: references source and entity pages where underlying information lives. -->

Key data, tables, or reasoning that supports the answer. Reference source pages
and entity pages where the underlying information lives.

### Confidence and limitations
<!-- PURPOSE: Honest assessment of answer quality. Done well: states confidence level, missing data, assumptions, and what would change the conclusion. -->

How confident is this answer? What's missing? What assumptions were made?
What would change the conclusion?

### Open threads
<!-- PURPOSE: Follow-up questions raised by this analysis. Done well: each thread is specific enough to become its own Analysis entity. -->

What follow-up questions does this analysis raise? What sources would
strengthen or challenge the conclusion?

## Naming convention

Filename: `<slug>.md` using a short description of the question.
Examples: `metric-comparison-across-products.md`, `failure-modes-example-equipment.md`
