# Process Page Template

## Frontmatter

```yaml
---
title: Process Name
id: ""                             # unique identifier: <slug> matching filename
type: process
aliases: ["Process Name"]          # MUST include exact Title Case name
tags: []                           # lowercase kebab-case keywords, no spaces (e.g. "your-primary-domain")
summary: ""                        # one-line summary of this process
source_count: 0
created: YYYY-MM-DD
last_updated: YYYY-MM-DD
meta:
  scope_path: ""                   # primary taxonomy position
  secondary_scope_paths: []        # additional taxonomy paths (not freeform tags)
  schema_version: "1.1.0"
  focus_version: "1.0.0"
  project_id: ""
---
```

## Sections

### Description
<!-- PURPOSE: What this process is, what it achieves, and where it is used industrially. Done well: 2-3 paragraphs that give a process engineer full context. -->

What this process is, what it achieves, where it is used industrially.
2-3 paragraphs.

### Key internals used
<!-- PURPOSE: Which key components are used and why. Done well: links to equipment pages, distinguishes standard vs. emerging equipment. -->

Which key components are typically used in this process and why.
Link to equipment pages. Note which equipment types are standard vs. emerging.

### Operating conditions
<!-- PURPOSE: Typical operating parameter ranges in table format. Done well: covers temperature, pressure, flow rates, compositions with units and source citations. -->

Typical ranges for key operating parameters (temperature, pressure, flow rates,
compositions, etc.). Table format preferred.

### Performance drivers
<!-- PURPOSE: Key variables that determine process performance. Done well: identifies optimization levers and links to relevant fundamentals pages. -->

What determines whether this process works well or poorly. The key variables
an engineer would optimize. Link to relevant fundamentals pages.

### Design considerations
<!-- PURPOSE: Practical design rules, rules of thumb, and common pitfalls. Done well: actionable guidance a process engineer needs when specifying this. -->

Practical design rules, rules of thumb, common pitfalls. What a process engineer
needs to know when specifying this.

### See also
<!-- PURPOSE: Navigation to related processes, equipment, and fundamentals. Done well: links are relevant, not just tangentially related. -->

Wikilinks to related processes, equipment, and fundamentals.

### Sources
<!-- PURPOSE: Complete list of sources that contributed to this page. Done well: every source is linked, none missing. -->

All sources that contributed to this page.

## Naming convention

Filename: `<slug>.md` in kebab-case.
Examples: `gas-absorption-chemisorption.md`, `post-combustion-co2-capture.md`
