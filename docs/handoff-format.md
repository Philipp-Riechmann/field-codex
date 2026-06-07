# Editor → Wiki Agent Handoff Format

## Purpose

This defines the standardized handoff package that the Wiki Agent receives when
triggered for source ingestion. The format is identical whether the package was
assembled by the Editor (via human Q&A, MVP) or by the Research Agent (future).

## Isolation boundary

The Wiki Agent:

- **Receives:** the handoff package defined below
- **Can read:** wiki folder (existing entities, config files: schema.yaml,
  taxonomy.yaml, focus.md)
- **Can write:** wiki folder (source pages, entity pages, overview pages)
- **Cannot see:** conversation history, project CLAUDE.md, docs/, or any context
  about how the handoff was produced

## Handoff package structure

```yaml
# 1. Source file pointer
file_path: "/path/to/original_file.pdf"   # Wiki Agent reads the file itself
                                           # (PDF, HTML, text — handles extraction)

# 2. Research metadata
# Normally produced by the Research Agent. For MVP, produced by Editor asking the
# human. The Wiki Agent trusts these values. It may flag inconsistencies but
# does not override them.
research_metadata:
  source_type: "paper"                     # one of 12 enum values
  trust_level: "high"                      # high / medium / low
  freshness_relevance: "durable"           # durable / time-sensitive / ephemeral
  privacy: "public"                        # public / internal / restricted
  scope_path: "your-primary-domain/subcategory-a/"
  secondary_scope_paths: []                       # optional additional taxonomy paths

# 2b. Ingestion tier override (optional operator directive)
# Absent/null normally — the Wiki Agent derives the tier from the composite
# relevance score it computes at ingest. Set this ONLY to force a tier,
# overriding the score. The Wiki Agent uses it instead of the score-derived
# tier (wiki-agent.md Step 1) and mirrors it into the source-page frontmatter as
# meta.ingestion_tier_override (per decision Q51) so the override is auditable.
# This is a processing directive, not a schema source field — it lives at the
# handoff top level, not inside research_metadata.
ingestion_tier_override: null              # null | full | partial | record-only

# 3. Source origin
source_url: "https://doi.org/10.1016/..."  # where the document was obtained
                                           # null if no URL (e.g., internal scan)
retrieval_date: "2026-05-16"              # when the source was obtained (ISO 8601)

# 4. Project context
project_id: "field-codex"                  # which project instance

# 5. Human notes (optional)
# Free-text context from the user that may help the Wiki Agent prioritize
# extraction or understand the document's significance.
notes: "Seminal paper on the core correlation. Pay attention to Table 3."
       # null if no additional context provided
```

## How the handoff is produced (MVP)

1. User provides source to Editor (attaches file, provides URL, or pastes text)
2. Editor conducts structured Q&A with the user:
   - What type of source is this? (paper, patent, datasheet, etc.)
   - How reliable? (high / medium / low)
   - Time-sensitive or durable?
   - Public or internal?
   - Where should it be filed? (scope_path — or "figure it out")
   - Any context the Wiki Agent should know?
3. Editor saves the file to the inbox location
4. Editor assembles the handoff package from the user's answers
5. Editor spawns the Wiki Agent sub-agent with the handoff

If the user says "figure it out" for any field, the Editor makes its best guess
based on the filename, URL, and any context. This may produce errors — the Wiki
Agent will flag inconsistencies it detects.

## How the handoff is produced (future — Research Agent)

1. Research Agent discovers source via configured feeds
2. Research Agent classifies it (source_type, trust_level, scope_path, etc.)
3. Research Agent saves the file and produces the handoff package
4. Wiki Agent is triggered automatically

The format is identical. The Wiki Agent cannot tell the difference.

## What the Wiki Agent does after receiving handoff

1. Reads the original file at `file_path` (handles PDF, images, tables, etc.)
2. Reads config files from wiki folder (schema.yaml, taxonomy.yaml, focus.md)
3. Extracts structured metadata (title, authors, date, etc.)
4. Extracts claims from the document
5. Scans wiki folder for existing entities (entity resolution)
6. Creates source page
7. Creates or updates entity pages
8. Updates overview page for the affected scope_path node
9. Validates all written pages against schema
10. Returns a summary report to the Editor

## Wiki Agent return format

After completing ingestion, the Wiki Agent returns:

```yaml
result:
  status: "success"              # success / partial / failed

  source_page:
    path: "wiki/sources/2026-05-16-smith-example-source.md"
    title: "Example source title"
    scope_path: "your-primary-domain/subcategory-a/"

  entities_created:
    - path: "wiki/equipment/example-entity.md"
      title: "Example Entity"
      type: "equipment"

  entities_updated:
    - path: "wiki/vendors/example-vendor.md"
      title: "Example Vendor"
      claims_added: 2

  overview_updated: "wiki/overviews/your-primary-domain-subcategory-a.md"

  warnings: []                   # issues encountered but not fatal
                                 # e.g., "Ambiguous entity match: created new
                                 # page for 'Example Entity B' — may be duplicate
                                 # of 'Example Entity'"
  errors: []                     # fatal issues (if status != success)
```

## Notes

- The Wiki Agent reads the file directly — it handles PDF extraction including
  images and tables (not just text). This preserves information that text-only
  extraction would lose.
- Long documents (books, large reports) may need chunking — future optimization,
  not MVP scope.
- The Editor presents the return summary to the user in readable format.
- If the Wiki Agent detects the scope_path doesn't match the document content
  vs. focus.md, it logs a warning but does NOT override the research_metadata.
  The human (via Editor) decides whether to reclassify.
