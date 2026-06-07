# Vendor Page Template

## Frontmatter

```yaml
---
title: Vendor Name
id: ""                             # unique identifier: <slug> matching filename
type: vendor
aliases: ["Vendor Name"]           # MUST include exact Title Case name
role: vendor | competitor | both
website: ""
tags: []                           # lowercase kebab-case keywords, no spaces (e.g. "your-primary-domain")
summary: ""                        # one-line summary of this vendor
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

### Overview
<!-- PURPOSE: Who the vendor is and their position in your domain. Done well: headquarters, core competency, and market position are clear in one paragraph. -->

Who they are, where they're headquartered, what they're known for in
your domain.

### Product lines
<!-- PURPOSE: Product families organized by category with links to equipment pages. Done well: every known product family is listed and linked where wiki pages exist. -->

What product families they offer. Organized by category. Link to equipment
pages where they exist.

### Key components
<!-- PURPOSE: Notable or widely-used products with differentiators. Done well: reader understands what makes each product distinct in the market. -->

Their most notable or widely-used products. Brief description of each with
key differentiators.

### Proprietary technologies
<!-- PURPOSE: Patented or proprietary technologies and what makes them unique. Done well: clearly states what is proprietary vs. commodity and how it differs from competitors. -->

Patented or proprietary technologies they hold. What's unique about their
approach vs. competitors.

### Notable applications
<!-- PURPOSE: Known installations, case studies, or reference projects. Done well: specific named projects with industries, not vague claims. -->

Known installations, case studies, or reference projects. Industries served.

### Sources
<!-- PURPOSE: Complete list of sources that contributed to this page. Done well: every source is linked, none missing. -->

All sources that contributed to this page.

## Naming convention

Filename: `<slug>.md` in kebab-case. Use the company name.
Examples: `example-vendor.md`, `vendor-b.md`, `vendor-c.md`
