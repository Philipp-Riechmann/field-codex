# Standard Page Template

## Frontmatter

```yaml
---
title: "Standard Designation -- Short Title"
id: ""                             # unique identifier: <slug> matching filename
type: standard
aliases: ["Standard Designation -- Short Title", "SHORT-CODE"]
issuing_body: ""                   # ISO, ASME, API, DIN, etc.
designation: ""                    # e.g., "API 752", "ISO 14001"
year: YYYY                         # publication or revision year
status: active | superseded | withdrawn
tags: []                           # lowercase kebab-case keywords, no spaces (e.g. "your-primary-domain")
summary: ""                        # one-line summary of this standard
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

### Scope
<!-- PURPOSE: What this standard covers, as defined by the standard itself. Done well: reader knows immediately whether this standard is relevant to their work. -->

What this standard covers -- as defined by the standard itself.

### Key requirements
<!-- PURPOSE: Most relevant requirements for component design, testing, or operation in your domain. Done well: focused on what matters for wiki users, not a full reproduction of the standard. -->

The most relevant requirements for component design, testing,
or operation. Not a full reproduction -- focus on what matters for wiki users.

### Relevance to wiki scope
<!-- PURPOSE: Why this standard matters in the wiki's context. Done well: names specific equipment, processes, or design decisions it constrains. -->

Why this standard matters in the context of the wiki's focus. Which equipment,
processes, or design decisions does it constrain?

### Related standards
<!-- PURPOSE: Standards that complement, supersede, or conflict with this one. Done well: relationships are explained, not just listed. -->

Other standards that complement, supersede, or conflict with this one.

### See also
<!-- PURPOSE: Navigation to equipment and process pages affected by this standard. -->

Equipment and process pages affected by this standard.

### Sources
<!-- PURPOSE: The standard document itself (as a source page) and interpretive sources. Done well: every source is linked. -->

The standard document itself (as a source page) and any sources that discuss
or interpret it.

## Naming convention

Filename: `<slug>.md` using the standard designation in lowercase.
Examples: `api-752.md`, `iso-14001.md`, `din-28181.md`
