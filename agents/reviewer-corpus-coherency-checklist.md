# Reviewer — Corpus Coherency Checklist

Loaded on demand by the Reviewer agent when running a cross-page coherency pass.
This is a **semantic** tier — it catches wiki↔wiki disagreements that no per-page
lint or source-fidelity audit can see. The mechanical half of cross-page checking
(count reconciliation, overview index completeness, metadata constancy) lives in
`validate.py` and runs deterministically on every full validation.

## Scope guard

This checklist audits **cross-page** coherence only. It must NOT re-audit:

- Within-page numeric coherence (conventions.md transcription guard + F4)
- Source-vs-source contradictions on one entity page (lint #1 + F8)
- Link resolution or frontmatter schema (validate.py)

---

## Checks

### CC1 — Cross-page value contradiction

Same entity + same attribute given conflicting values on different pages (detail
page vs. overview, or two detail pages). Numeric specs, categorical claims, dates.

Examples: overview states k_G range X while the detail page states Y for the same
dataset; parent equipment page states [key metric] ≤ 0.35 m while the child page and
fundamentals page both say ≤ 0.30 m for the same source.

### CC2 — Threshold / bound / scope conflation

A value stated as a range floor/ceiling that is actually a model-applicability
threshold, or a value given without the scope qualifier that distinguishes it from
a conflicting value on another page.

Example: "65–150 mm" thickness range where 65 mm is a model-equivalence threshold,
not the physical design-range floor (which is 20 mm per other pages).

### CC3 — Terminology / vocabulary drift

One concept labelled inconsistently across pages, or one term used with two
meanings. Use `aliases`/`tags` in frontmatter as the reference vocabulary.

### CC4 — Stale synthesis prose

An overview or hub page summarizes claims the detail pages no longer contain, omits
entities/categories that now exist, or reports counts that don't match reality.
The mechanical count check (validate.py `check_count_reconciliation`) catches the
numeric half; this check catches the prose half.

---

## Method — map-reduce locate → verify

### Map phase (fan-out, parallel)

Partition the corpus by subdirectory. Each worker reads its pages and returns a
**compact digest** per page — no prose, no detection:

- `id`, `type`, `title`, declared `parent`/`scope_path`, `aliases`, `tags`
- Extracted (attribute → value → source-ref) pairs from summary + parameter tables,
  each tagged: `numeric` | `temporal` | `named-entity` | `definition` | `categorical`
- Outbound links as (anchor-text → target-id) and the relationship each asserts
- Any cross-page claim sentences ("X is a type of Y", "X outperforms Z")

Workers extract; they do **not** judge.

### Reduce phase (central, single context)

Collect digests. Cluster claims by (entity + attribute). Run checks CC1–CC4 across
the merged index. For every candidate conflict, **apply the not-a-contradiction
guard before promoting it to a finding.**

### Not-a-contradiction guard (mandatory)

Before promoting any candidate to a finding, confirm it is **none** of:

- **Rounding / precision** — values agree within stated significant figures
- **Units / formatting** — same quantity in different units or notation
- **Scope / qualifier** — the two figures describe different scopes (e.g. one
  section vs. whole column); if reconcilable with a qualifier, demote to `consider`
  (missing qualifier), not `blocker`/`harden`
- **Temporal validity** — values hold for different time periods or versions
- **Subjective attribution** — "X believes Y" is not a factual assertion of Y
- **Counting artifact** — verify the denominator before flagging a count mismatch

If any guard applies, drop the candidate (note it under "Coherence that held" if
instructive).

---

## Trigger

- **Incremental:** Run when an ingestion touched any overview or synthesis page.
- **Full sweep:** Fold into Tier B (monthly) — Tier B already reads across all
  entity pages, so the cost model fits.

## Severity

- `blocker` — contradiction that makes the corpus actively misleading
- `harden` — real incoherence with low blast radius
- `consider` — stylistic/structural drift that doesn't change meaning

## Output

Findings go into `review/review-queue.md` using the standard finding format.
Set `source_agent: reviewer (corpus-coherency)`.
