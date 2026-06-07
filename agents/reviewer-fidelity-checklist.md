# Reviewer Fidelity Checklist — Tier A-deep (source-fidelity audit)

Loaded on demand when the Editor triggers **Tier A-deep**. Parallel to
`agents/reviewer-checklist.md` (the 26-check internal lint). These checks are
**additive** — they never duplicate the 26 lint checks. The lint verifies the
wiki against *itself* (consistency, citations, structure); this checklist
verifies the wiki against *the source*.

Full methodology and rationale: `docs/coherence-review-methodology.md`. This file
is the operational procedure; read the spec for the *why*. Worked failure
examples: `review/scientific-correctness-casebook.md`.

---

## The one rule that makes this work: read blind

**Read and extract the source BEFORE opening any wiki page.** Reading the wiki
first anchors you: you confirm what is present and go blind to what is altered or
missing (omission — the most dangerous failure — becomes structurally invisible).

This is also why this audit **cannot be folded into the Wiki Agent's own
ingestion run**, even though that agent already has the PDF loaded: the author has
anchored on its own interpretation and will re-confirm its own misreadings
(casebook Challenges 1–2). Independence is the product being bought here; the
re-load of the source is the price of it. Do not try to optimize it away by
reusing the ingesting agent's context.

---

## Procedure (blind back-extraction)

1. Read `config/focus.md` first — needed to classify omissions as in-scope vs.
   out-of-scope (the main false-positive source).
2. Read the source PDF (`raw/<filename>`) independently. **Figure access is a
   prerequisite** for any source whose load-bearing values live in figures/tables:
   render pages to images (`pymupdf`/`fitz`, crop + 400–600 dpi upscale) rather
   than trusting the `pdftotext` layer, which mangles dense tables and equations.
   Any figure-derived value you could not actually re-read must be recorded as
   "figure-derived, not independently re-verified" — not "correct."
3. Produce an independent extract: every quantitative value (with units,
   conditions, locator), key qualitative claims (preserve the source's hedging),
   and a ranked list of the source's own emphasis. Mark each item in/out of scope.
4. **Then** open the source page + every page in its "Entities touched."
5. Diff extract → wiki (present-correct / present-altered / absent-in-scope /
   absent-out-of-scope), then scan wiki → extract for claims with no source basis
   (hallucination check).
6. Write the fidelity report (template in `config/templates/`; format in spec §E).

---

## Checks (F1–F8)

| Check | Default severity | What it catches |
|-------|------------------|-----------------|
| **F1 Misinterpretation** | critical | Wiki contradicts source: reversed relationship, wrong direction, result attributed to the wrong variable/condition. |
| **F2 Overinterpretation** | moderate | Claim broader than source warrants: stripped conditions/caveats, model output shown as measured data, hedging flattened, correlation applied out of range, point generalized to trend. |
| **F3 Omission** | moderate | Load-bearing, in-scope finding absent and not flagged as a deliberate omission. |
| **F4 Quantitative fidelity** | critical | Wrong digit/unit/sig-figs, value from wrong row/column, conditions detached from value. (See note below — the typo/coherence slice now lives upstream.) |
| **F5 Salience** | minor | Wiki emphasis tracks neither the source's emphasis nor a scope-based reason to diverge. |
| **F6 Distillation** | minor | Verbatim dumping or generic padding untraceable to the source. |
| **F7 Provenance granularity** | minor | Entity claim cannot trace through a source-page locator to a figure/table/page in ≤2 hops. |
| **F8 Cross-source coherence** | moderate | (`source_count ≥ 2`) contradictions not surfaced; non-comparable datasets falsely merged (F8a). |

Every finding MUST carry a **source locator** (figure/table/section/page in the
raw file). A finding without one is unverifiable; a claim you cannot locate in the
source is itself a finding (possible hallucination).

---

## Two standing lessons (encoded from the pilots)

**L-a — Scrutinize *added explanation* against the source (this checklist's job).**
The Wiki Agent transcribes data well but adds "Operating principle" / "Physical
significance" / reference-annotation prose that is plausible domain background, not
grounded in the cited source — and in the worst cases contradicts it (casebook
FID-1, FID-2, FID-4). **Default rule:** any mechanistic or comparative claim on a
single-source page that is not in that source is a finding (F1 if it contradicts
the source, F2 if it merely overreaches), regardless of how internally consistent
or well-formatted it is. The 26-check lint passes all of these; only the blind
read catches them.

**L-b — Numeric row-coherence is now an UPSTREAM guard, not your job to re-derive.**
The "re-check every table cell against its row mean/median, watch for decimal
typos" rule (casebook FID-5, pilot-2 systemic) is enforced at extraction time in
`agents/wiki-agent/conventions.md` ("Numeric coherence at transcription"). Here,
F4 is therefore **verification, not derivation**: confirm the wiki value against
the raw locator, and confirm that any data-quality callout the Wiki Agent raised
matches the source. If you find a coherence error the inline guard *should* have
caught, that is evidence the guard failed — file it as `systemic` against
`conventions.md`, not just as a one-off page fix.

---

## Escalation (spec §D)

If a sampled source yields ≥1 critical fidelity error (F1 or F4):
1. Full audit of every wiki page derived from that source.
2. File a `systemic` finding against the ingestion run / configuration that
   produced it.
3. Consider whether the same error pattern affects other sources from the same
   period or Wiki Agent configuration.

Finding `type:` values: `fidelity` (F1/F4), `overinterpretation` (F2),
`omission` (F3), `salience` (F5), `balance` (wiki-level audit). Append to
`review/review-queue.md` in the standard reviewer format. You are an auditor, not
an editor — propose fixes, never modify wiki pages.
