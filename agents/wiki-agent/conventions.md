# Wiki Conventions — Shared Reference

This file is loaded by every pipeline step that writes wiki pages (Steps 3–5).
It defines formatting, naming, linking, and callout rules. Follow these exactly.

---

## Math formatting (C7)

Use **Obsidian LaTeX** for all mathematical content. Obsidian renders `$...$`
(inline) and `$$...$$` (display) via MathJax.

- Inline math: `$\Delta P$`, `$k_La$`, `$\pm 20\%$`, `$\leq 100$`
- Display math (standalone equations):
  ```
  $$\text{[key metric]} = \frac{H}{N_t}$$
  ```
- Greek letters: `$\alpha$`, `$\beta$`, `$\Delta$`, `$\lambda$`, `$\eta$`
- Subscripts/superscripts: `$a_p$`, `$m^2/m^3$`, `$k_L$`
- Comparison operators: `$\approx$`, `$\leq$`, `$\geq$`, `$\neq$`
- Arithmetic: `$\pm$`, `$\times$`, `$\div$`

**Never use raw Unicode math symbols** (±, ×, ÷, ≈, ≤, ≥, ≠, Δ, α, β, etc.)
outside LaTeX delimiters. The validator flags these as errors.

**Units in running text** may remain plain when no math operator is involved:
"250 m²/m³" is acceptable as a unit label. But "[key metric] $\leq$ 0.6 m" uses LaTeX
for the operator.

---

## Callout conventions

- `> [!warning] Contradiction: ...` — when sources disagree on a factual claim
- `> [!warning] Vendor perspective: ...` — when data comes from a vendor-authored
  source (always flag, regardless of trust_level)
- `> [!question] Gap: ...` — when important data is missing or not yet found
- `> [!tip] Lead: ...` — when a source suggests something worth investigating

**REQUIRED: Gap callouts for empty template sections.** Every section defined in
the page template that cannot be populated from the current ingestion MUST contain
a `> [!question] Gap:` callout explaining what is missing and why.

---

## Cross-referencing rules

### First-mention linking (C1)

Link every entity mention to its page on **first occurrence per page**.
Subsequent mentions use plain text (no link). A mention is linkable ONLY if
the **exact page title or alias** appears. Partial name matches are never
linkable. The validator checks this mechanically.

### Link format

- **Standard markdown links** for all internal references:
  `[Display Text](relative/path/to-file.md)` — NOT wikilinks.
- Display text is human-readable (no dashes, no slug).
- Relative paths from the current file's directory.
- **Section-level source references** on entity pages: link to the source page
  WITHOUT section anchors. Include section info in display text only:
  `[Author & Author 2014, Section 4.2](../sources/author-2014-example-topic.md)`
- **CRITICAL:** Only link to pages that exist. Use plain text otherwise.
- **Index/overview links** use paths relative to `wiki/` or `wiki/overviews/`.

---

## Naming and formatting

| Rule | Detail |
|------|--------|
| Filenames | `kebab-case.md` — lowercase, hyphens, no spaces, no special chars |
| Page titles | Title Case in frontmatter `title` field |
| Aliases | MUST include the exact display name |
| Tags | `kebab-case` — no spaces, no apostrophes. Multi-word join with hyphens. |
| Dates | `YYYY-MM-DD` everywhere |
| IDs | `<type>/<slug>` — matches folder/filename without .md |
| Frontmatter | Line 1 is `---`. Display fields top-level; system fields under `meta:`. |
| Never modify | Files in `raw/` |
| Never delete | Wiki pages — deprecate with `> [!note] Deprecated` |
| Never create | Files in wiki root — all pages go in type-specific subfolders |

---

## Frontmatter structure

Every wiki page starts with `---` on line 1. Frontmatter splits into **display
fields** (top-level, human-useful) and **meta fields** (under `meta:`, system
bookkeeping). See templates for type-specific field lists.

The optional `parent` field (value = parent's `id`) creates a sub-category
hierarchy. Rules: same entity type only, parent must exist, at most one parent
per page.

---

## Citation style — narrative vs. parenthetical (C2)

Numbered `[\[N\]](#^ref-N)` citations are **parenthetical only**. Never use a
citation number as a narrative subject. When the source is the grammatical
subject, name the author:

- **Correct:** "Vendor-B (2026) reports capacity factors of 2.8 [\[3\]](#^ref-3)."
- **Incorrect:** "According to [\[3\]](#^ref-3), capacity factors reach 2.8."

---

## Entity page citation format

The wiki is an **Obsidian vault**. Citations use block-reference links so
clicking `[1]` jumps to its reference entry.

**At source_count = 1:** No citation infrastructure. Attribution is implicit.

**At source_count >= 2:** Two-layer numbered structure:

**Inline citations** — `[\[N\]](#^ref-N)` renders as clickable `[1]`:
```
Example-Product-A achieves $\text{[key metric]} = 0.3$–$0.6$ m [\[1\]](#^ref-1).
Multiple sources: [\[1\]](#^ref-1)[\[3\]](#^ref-3).
```
Bare `[1]`, comma-grouped `[1,3]`, and HTML-anchor `[1](#ref-1)` are INVALID.

**Key parameters table** — Source column uses citation links, never verbose names:
```
| $\text{[key metric]}$ (Example-Product-A) | 400–500 mm | standard test conditions | [\[1\]](#^ref-1) |
```

**References section** — `## References` at page bottom. Each entry is a
single-line paragraph ending in `^ref-N`:
```
## References

[1] [Author & Author (2014)](../sources/author-2014-example-topic.md) — Performance data. ^ref-1

[2] [Vendor-B (2022)](../sources/vendor-b-product-2022.md) — Commercial datasheet. ^ref-2
```

**CRITICAL:** Blank line between each entry. Without it, Obsidian only
recognizes the last `^ref-N` — all earlier citations become dead links.

Numbers assigned in ingestion order. `source_count` must match References
entry count. When the second source arrives, restructure to two-layer format.

---

## Uniform claim attribution (C5)

Every claim carries a standard citation. No per-claim editorial phrasing
("vendor claims suggest...", "according to the manufacturer..."). Source
quality signals live on the **source page** (`source_type`, `trust_level`).

The `> [!warning] Vendor perspective:` callout is valid at **section/page
level** for exclusively vendor-sourced data. C5 prohibits per-claim
editorializing, not structural callouts.

---

## Integrate, don't append

When updating entity pages (source_count N to N+1): synthesize into existing
narratives. Confirms existing claim without new data? Add citation + References
entry only — no body growth. New information? Add proportionally. Contradiction?
Add `> [!warning] Contradiction:` callout. Never create per-source subsections.

---

## Source page conventions

### Entities touched

The "Entities touched" section of every source page MUST list ALL pages created or
updated during the ingestion, including:

- Entity pages (equipment, fundamentals, vendors) — use standard markdown links:
  `[Entity Title](../type/slug.md)`
- **Overviews updated** — a dedicated subsection listing every overview page updated
  during this ingestion. Format:

  ```
  **Overviews updated:** [Overview: Example Category](../overviews/category-a-subcategory-1.md), [Wiki Overview](../overviews/general.md)
  ```

If no overview pages were updated, omit the subsection. If overviews were updated but
not listed, the Editor flags this as a bidirectional linking violation (Check 8).

---

### Raw document link (required)

Every source page body begins with a **Raw document** link on the first line
after frontmatter (before any callouts or headings):

```
**Raw document:** [filename.pdf](raw/filename.pdf)
```

The filename must match the `meta.raw_file` value. This gives readers a single
canonical place to open the full source file without hunting through inline
locators.

### Source-page locator chain (C3)

Entity pages link to **source pages**, never directly to raw PDFs. Source pages
contain locators with raw PDF links. Chain: entity page -> source page -> raw PDF.

### Inline source locators

When referencing a specific location within a source, use these canonical forms:

- `Table N` — e.g. "Table 3", "Table 2a"
- `Fig N` or `Figure N` — e.g. "Fig 4.16", "Figure 9"
- `Section N` — e.g. "Section 4.2"
- `p. M` — printed page number, e.g. "p. 6", "pp. 12–14"

**On entity pages:** locators appear as plain canonical labels only — no raw-PDF
links. The reader follows the locator chain (entity page → source page → raw PDF).

**On source pages:** EVERY locator reference — in data tables, prose, summaries,
key findings, section headings — MUST be a clickable raw-PDF link:
`[Table 3, p. 8](raw/filename.pdf#page=8)`. The source page is the terminal
point of the locator chain; unlinked locator text here is a dead end for the
reader.

### Raw PDF linking

Source page references MUST be clickable links to `raw/<filename>.pdf#page=N`
(relative to `wiki/sources/`). `#page=N` uses PDF page numbers (1-indexed from
file start), not printed page numbers.

### Source location column

Every data table on a source page MUST include a `Source location` column (last
column) linking to the specific raw PDF page. For tables where all rows share
one location, every row still gets the link.

---

## Source page length by tier (C4)

- **Full** (composite 7–9): 3–5 paragraph summary + key data + key findings
- **Partial** (composite 4–6): 1–2 paragraph summary + key data only
- **Record-only** (composite 1–3): 2–3 sentence bibliographic record

Tier is a ceiling, not a target.

---

## Index page conventions

Section ordering: Overviews (hierarchical) -> Equipment -> Fundamentals ->
Vendors -> Sources (always last). Parent-child entities render as nested lists.

---

## Superseded sources

On entity update, check cited sources for `superseded_by` field. If set:
replace/supplement citation with superseding source, add "(superseded)" to old
References entry, keep old entry for audit trail.

---

## Proportional content rule

Entity page content from a source ~ **10–20%** of what the source says about
that entity. Single sentence -> 1–2 sentences. Paragraph -> 2–4 sentences.
Full subsection -> 1–2 short paragraphs. Never pad beyond source data.

---

## Numeric coherence at transcription (data-quality guard)

When transcribing any **numeric range or set of tabular values**, sanity-check
the values against each other *before* writing them. This is an internal-coherence
check — it needs only the source you already have open, not a second opinion — so
it belongs here at extraction time, not in a downstream review. Run on every
range/table cell:

- **Range ordering:** stated minimum must be ≤ maximum. A printed "13.9–5.12"
  (max < min) is a source typo, not a valid range.
- **Range vs. central tendency:** if the source gives a mean/median for the same
  row, both must lie *within* the min–max. A range "5.12–13.9" with mean 3.42 is
  incoherent — 3.42 is below the stated minimum, so one bound is wrong.
- **Physical plausibility:** flag values that violate basic limits for the
  quantity (e.g. gas velocity 248 m/s in a packed column exceeds the speed of
  sound; effective-area fraction $a_f = 21$ exceeds unity 20×).
- **Decimal-place typos:** the most common source defect is a lost/shifted
  decimal (248 for 2.48; 13.9 for 1.39; 21 for 1.2). When a value fails a check
  above, test whether a single decimal shift restores coherence with the row mean.

**When a cell fails any check:** do NOT silently transcribe the printed value, and
do NOT silently "correct" it. Reproduce the printed value, then add a
`> [!warning] Data quality:` callout that (a) names the impossible/incoherent
printed value, (b) states the coherent reading with reasoning ("mean 3.42 implies
13.9 is a decimal typo for 1.39"), and (c) links the raw locator for human
verification.

**One bad cell ⇒ re-check the whole table.** A garbled table rarely has exactly
one bad cell. If any cell fails, re-run these checks on *every other cell in that
table* against its own row statistics before transcribing. (Real instance: one
source's Table 3 had three impossible cells, but only one was caught at ingestion;
the other two reached the wiki and required a later fidelity audit to find.)
