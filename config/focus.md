# focus.md — scope definitions per taxonomy node

> This is the wiki-level standing landscape definition. Sections correspond to
> `scope_path` nodes in `taxonomy.yaml`. Each section defines what is in/out of
> scope at that level, and carries a numeric `Priority:` used by the Research
> Agent to allocate the per-topic classification budget.
>
> **This file is the core knob of the whole tool.** The research pipeline parses
> every heading here as a `scope_path` with its priority and body text; any
> *leaf* heading not already covered by a hand-crafted feed in `sources.yaml`
> gets an auto-generated feed built from its body text. So: **adding a research
> area = adding a heading here** — no `sources.yaml` edit required.

---

<!-- ─────────────────────────────────────────────────────────────────────────
REPLACE EVERYTHING BELOW with your own domain. The two top-level sections and
their children are placeholders that show the expected shape:

  - One `## top-level/` heading per root in taxonomy.yaml (trailing slash by
    convention; the parser keys on the heading text -> scope_path).
  - `Priority: <float>` on its own line under each heading. Higher = more of the
    classification budget. 1.0 is a sensible default; raise the areas you care
    about most, lower the background ones.
  - **In scope / Out of scope** prose so the classifier (and you) stay honest
    about boundaries. Be concrete — name the things that are tempting but OUT.
  - Optional **Routing rule** to disambiguate sibling categories.

Leaf headings (no children) drive auto-feeds: write their body as dense domain
vocabulary — synonyms, product names, hyphenated compounds — because the feed
generator mines those words for search queries.
────────────────────────────────────────────────────────────────────────── -->

## your-primary-domain/
Priority: 1.0

**In scope:** One or two sentences describing the products, designs, vendors,
patents, research, and competitive activity that belong under this root.

**Out of scope:** What is tempting to file here but belongs elsewhere — name the
sibling root it should go to instead.

**Routing rule:** A one-line test a reader (or the classifier) can apply to
decide whether something belongs under this root vs. a sibling.

### subcategory-a/
Priority: 1.0

A leaf heading. Write the body as dense domain terms the feed generator can
mine: the canonical name, common synonyms, key sub-types, and the
hyphenated-compound jargon practitioners actually search for.

### subcategory-b/
Priority: 0.6

Another leaf, lower priority — it will still be swept, but receives a smaller
share of the classification budget than the Priority-1.0 areas.

---

## your-secondary-domain/
Priority: 0.8

**In scope:** The second root. A common pattern is one root for "things you can
buy/build" and another for "the underlying science", but use whatever division
fits your field.

**Out of scope:** Point back at the primary root (or wherever the overlap goes).

### subcategory-c/
Priority: 1.0

<!-- Detailed per-leaf scope definitions grow with the wiki: expand a node when
     you start actively researching it. -->
