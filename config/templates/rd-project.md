# R&D Project Page Template

## Frontmatter

```yaml
---
title: "Project Name"
id: ""                             # unique identifier: <slug> matching filename
type: rd_project
aliases: ["Project Name"]
status: active | completed | paused | cancelled
start_date: YYYY-MM-DD
target_date: YYYY-MM-DD           # optional
tags: []                           # lowercase kebab-case keywords, no spaces (e.g. "your-primary-domain")
summary: ""                        # one-line summary of this project
created: YYYY-MM-DD
last_updated: YYYY-MM-DD
meta:
  scope_path: ""                   # primary taxonomy position (where the product sits)
  secondary_scope_paths: []        # e.g., the process application
  schema_version: "1.1.0"
  focus_version: "1.0.0"
  project_id: ""
---
```

## Sections

### Research focus
<!-- PURPOSE: Specific question or objective this project pursues, narrowing the wiki-level focus. Done well: target application, constraints, and success criteria are all stated. -->

What specific question or objective this project is pursuing. This section
narrows the wiki-level focus (focus.md) -- it may never expand beyond it.
Include: target application, constraints, success criteria.

### Key questions
<!-- PURPOSE: Numbered sub-questions with links to Analysis pages where answers exist. Done well: every question either links to an answer or is marked unanswered. -->

Numbered list of specific sub-questions this project needs to answer.
Link to Analysis pages where answers exist.

1. Question -> [Answer Page](../analysis/answer-page.md) or *(not yet answered)*
2. ...

### Background
<!-- PURPOSE: Context for why this project exists, grounded in existing wiki knowledge. Done well: links to relevant fundamentals and equipment pages, explains motivation. -->

Brief context: why this project exists, what motivated it, what's already
known from the wiki's general knowledge base. Link to relevant fundamentals
and equipment pages.

### Hypotheses
<!-- PURPOSE: Working hypotheses with evidence status. Done well: each is marked untested/supported/refuted/revised and updated as evidence accumulates. -->

Working hypotheses the project is testing. Update as evidence accumulates.
Mark each as: untested | supported | refuted | revised.

### Progress
<!-- PURPOSE: Chronological log of key developments. Done well: brief entries -- details live in analysis and source pages. -->

Chronological log of key developments, decisions, and results. Keep brief --
details live in analysis pages and source pages.

### Related entities
<!-- PURPOSE: Links to equipment, vendors, fundamentals, and processes most relevant to this project. Done well: all relevant entities are linked. -->

Links to equipment, vendors, fundamentals, and processes most relevant to
this project.

### Sources
<!-- PURPOSE: Sources ingested specifically for this project. Done well: distinguishes project-specific sources from general wiki sources. -->

Sources ingested specifically for this project (vs. general wiki sources).

## Naming convention

Filename: `<slug>.md` using a short project identifier.
Examples: `product-selection-study.md`, `failure-resist