# Equipment Page Template

## Frontmatter

```yaml
---
title: Equipment Name
id: ""                             # unique identifier: <slug> matching filename
type: equipment
aliases: ["Equipment Name"]        # MUST include exact Title Case name
tags: []                           # lowercase kebab-case keywords, no spaces (e.g. "example-equipment")
summary: ""                        # one-line summary of this equipment
source_count: 0                    # increment each time a new source covers this entity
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
<!-- MATH: Use $...$ for inline and $$...$$ for display equations. No raw Unicode math symbols. -->
<!-- PURPOSE: 2-3 paragraph overview of what this equipment is, its purpose, and landscape position. Done well: a domain expert unfamiliar with this specific product understands it immediately. -->

Brief overview of what this equipment is, its purpose, and where it fits in the
broader landscape. 2-3 paragraphs. Written for a domain expert who may not know
this specific product.

### Operating principle
<!-- PURPOSE: Physical/chemical mechanism explained clearly. Done well: an engineer from an adjacent field could understand it. -->

How it works. The physical/chemical mechanism. Written clearly enough that an
engineer from an adjacent field could understand it.

### Key parameters
<!-- PURPOSE: Quantitative performance data table with conditions and citations. Done well: every value has units, conditions, and a source link. -->

Table of quantitative performance data. Include: parameter name, value/range,
conditions, source citation. Update as new sources add data points.

| Parameter | Value | Conditions | Source |
|-----------|-------|------------|--------|
| ... | ... | ... | [\[1\]](#^ref-1) |

<!-- Source column: on multi-source pages (source_count >= 2) use citation links
     [\[N\]](#^ref-N). See conventions.md "Entity page citation format". -->


### Variants
<!-- PURPOSE: Known variants/models with differentiating characteristics. Done well: reader knows which variant to select for a given application. -->

Known variants, models, or configurations. Describe how they differ and when
each is appropriate.

### Applications
<!-- PURPOSE: Specific named uses -- processes, industries, conditions. Done well: no "various applications"; every use is concrete and named. -->

What this equipment is used for. Which processes, which industries, which
conditions. Be specific -- not "various applications" but actual named uses.

### Vendors
<!-- PURPOSE: Links to vendor pages and note on market availability. Done well: clear whether single-vendor proprietary or multi-source. -->

Link to vendor entity pages. Note if this is a single-vendor proprietary product
or available from multiple manufacturers.

### Comparison with alternatives
<!-- PURPOSE: Head-to-head comparison with competing equipment for the same duty. Done well: table format with both advantages and disadvantages cited. -->

How does this compare to competing equipment for the same duty? Table format
preferred. Include both advantages and disadvantages.

### Known issues / limitations
<!-- PURPOSE: Failure modes, constraints, scale-up concerns, data gaps. Done well: flags real problems with evidence, uses Gap callouts for missing data. -->

What doesn't work well. Failure modes, operating constraints, scale-up concerns,
fouling, corrosion. Flag data gaps with `> [!question] Gap: ...` callouts.

### See also
<!-- PURPOSE: Navigation to related entity pages. Done well: links are relevant, not just tangentially related. -->

Standard markdown links to related entity pages (other equipment, concepts, processes).

### References
<!-- PURPOSE: Complete list of sources that contributed to this page. Done well: every source is linked, numbered, none missing. -->

List all sources that contributed to this page. Each entry is a single line
ending in a `^ref-N` block identifier (the target for `[\[N\]](#^ref-N)` body
citations): `[1] [Author et al. (YYYY)](../sources/slug.md) — Section/chapter details. ^ref-1`
See conventions.md "Entity page citation format" for the full rule.

## Callout conventions

- `> [!warning] Contradiction: ...` -- when sources disagree
- `> [!question] Gap: ...` -- when important data is missing
- `> [!tip] Lead: ...` -- when a source suggests something worth investigating

## Naming convention

Filename: `<slug>.md` in kebab-case. Use the product/equipment name.
Examples: `example-product-a.md`, `example-equipment-type.md`
