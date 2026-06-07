# Reviewer metrics snapshot — field schema

The Reviewer writes a weekly metrics snapshot to `review/metrics/YYYY-WNN.yaml`.
This is the field schema for that file, kept out of `agents/reviewer.md` so the
operational agent doc stays within its length budget. The Reviewer reads this
when it needs the full field list; the agent doc points here.

```yaml
week: "YYYY-WNN"
date: YYYY-MM-DD
review_mode: "A" | "A-delta"       # which mode was run
pages_checked: 0                   # total pages examined (all for A, subset for A-delta)
sources_ingested: 0
entities_created: 0
entities_updated: 0
research_leads_filed: 0
research_leads_open: 0
pass2_flags: 0
review_queue_open: 0
review_queue_resolved: 0
findings_by_severity:
  critical: 0
  moderate: 0
  minor: 0
ingestion_tiers:
  full: 0
  partial: 0
  record_only: 0
  overridden: 0
source_types: {}
trust_distribution:
  high: 0
  medium: 0
  low: 0
taxonomy_coverage:
  nodes_with_pages: 0
  nodes_empty: 0
pages_total:
  sources: 0
  equipment: 0
  processes: 0
  vendors: 0
  fundamentals: 0
  standards: 0
  projects: 0
  analyses: 0
  overviews: 0
```
