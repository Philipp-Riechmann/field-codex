# Fundamentals Page Template

## Frontmatter

```yaml
---
title: Concept Name
id: ""                             # unique identifier: <slug> matching filename
type: fundamentals
aliases: ["Concept Name"]          # MUST include Title Case name + common abbreviations/symbols
tags: []                           # lowercase kebab-case keywords, no spaces (e.g. "axial-dispersion")
summary: ""                        # one-line summary of this concept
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

### Definition
<!-- MATH: Use $...$ for inline and $$...$$ for display equations. No raw Unicode math symbols. -->
<!-- PURPOSE: Precise technical definition with units. Done well: an engineer from an adjacent field gets the concept immediately. -->

What this concept/parameter is. Precise technical definition with units.
Written for an engineer who may know the adjacent field but not this specific
parameter.

### Equations / models
<!-- PURPOSE: Key equations and correlations with applicability ranges. Done well: uses $...$ for inline and $$...$$ for display LaTeX; names each correlation and states its validity domain. -->

Key equations, correlations, and models. Use `$...$` for inline and `$$...$$`
for display equations. Include the names of correlations (e.g., "Rocha-Bravo-Fair
correlation") and their applicability ranges.

### Physical significance
<!-- PURPOSE: Intuitive explanation of what the parameter represents. Done well: reader understands what a high/low value means practically for design or operation. -->

What does this parameter physically represent? Why does it matter for design
or operation? What does a high/low value mean practically?

### Typical values / ranges
<!-- PURPOSE: Quantitative reference table by context. Done well: every value has conditions and a source citation. -->

Table of typical values by equipment type, system, or application. Include
conditions and source citations.

| Context | Value / Range | Conditions | Source |
|---------|---------------|------------|--------|
| ... | ... | ... | [\[1\]](#^ref-1) |

<!-- Source column: on multi-source pages (source_count >= 2) use citation links
     [\[N\]](#^ref-N). See conventions.md "Entity page citation format". -->


### How to improve
<!-- PURPOSE: Practical engineering guidance on influencing this parameter. Done well: identifies which design variables have the strongest effect with quantitative guidance where available. -->

What can an engineer do to increase/decrease this parameter? Which design
variables have the strongest effect? Practical guidance.

### Related concepts
<!-- PURPOSE: Links to connected fundamentals with brief relationship explanation. Done well: not just a list -- each link explains how the concepts interact. -->

Wikilinks to other fundamentals that are closely connected. Explain the
relationship briefly (not just a list).

### See also
<!-- PURPOSE: Navigation to equipment and process pages where this concept is most relevant. -->

Equipment and process pages where this concept is most relevant.

### Sources
<!-- PURPOSE: Complete list of sources that contributed to this page. Done well: every source is linked, none missing. -->

All sources that contributed to this page. At source_count >= 2 this section
is renamed `## References` and uses numbered entries with `^ref-N` block IDs —
see conventions.md "Entity page citation format".

## Naming convention

Filename: `<slug>.md` in kebab-case. Use the concept name, spell out abbreviations.
Examples: `example-performance-metric.md`, `key-design-parameter.md`, `example-derived-quantity.md`
