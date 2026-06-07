# Fidelity Report Template

<!-- PURPOSE: Output artifact of a Tier A-deep source-fidelity audit (blind
back-extraction). Written to review/fidelity/<source-slug>-fidelity-report.md by
the Reviewer agent running agents/reviewer-fidelity-checklist.md. NOT a wiki page:
no schema frontmatter, not validated by validate.py. The auditor's independent
extract is part of the record so a human can audit the auditor. Findings are ALSO
appended to review/review-queue.md in the standard reviewer format; this report is
the verifiable backing for them. -->

# Fidelity Report: <source-slug>

**Auditor:** <model + date>
**Source:** <raw/filename.pdf> (<N> pp; <citation>)
**Method:** Blind back-extraction per `docs/coherence-review-methodology.md` §B —
source read and extracted before any wiki page was opened.
**Figure access used:** <none (text-only) | pages X,Y rendered via pymupdf to
read figure/table values> — required for figure/table-heavy sources (§D). State
which load-bearing values were figure-derived and could NOT be independently
re-verified.

**Wiki pages checked (source page + every page in its "Entities touched"):**
- `wiki/sources/<slug>.md`
- <entity / fundamentals / vendor pages>
- <overviews>

---

## Independent extract (auditor's reading)

<!-- The ranked extract from Step B.2, written BEFORE opening wiki pages.
Included so the human can audit the auditor. -->

- Every quantitative value with units, conditions, and source locator
  (figure/table/page).
- Key qualitative claims with the source's own hedging language preserved.
- Ranked list of the source's own emphasis (abstract + conclusions + discussion).
- In-scope vs. out-of-scope per `config/focus.md` for each item.

---

## Headline

<One paragraph: the overall verdict and the most important finding(s).>

**Fidelity grade:** `clean | minor-issues | significant-issues | unreliable`

---

## Findings

<!-- Each finding in review-queue format; also appended to review-queue.md.
Every finding MUST carry a source locator. type: fidelity (F1/F4) |
overinterpretation (F2) | omission (F3) | salience (F5) | balance. -->

### FID-N — <title> `[fidelity / F<n>]` — **<severity>**

<detail: source says X (locator), wiki says Y (page:line); why it matters>

**Locator:** <figure/table/section/page in raw file>
**Fix:** <instruction the Wiki Agent could execute>

---

## Minor / quality notes (non-blocking)

<M1, M2 … — observations not rising to a filed finding.>

---

## Wiki-level balance audit

<Vendor neutrality; non-comparability (F8/F8a); topic bloat vs. evidence base.>

---

## Systemic finding

<If ≥1 critical (F1/F4): per §D escalation, full audit of all pages from the
source + a systemic finding against the ingestion run / configuration. If a
numeric row-coherence error appears that the inline ingestion guard
(conventions.md "Numeric coherence at transcription") should have caught, file it
as systemic against conventions.md — the guard failed.>

---

## Verification ledger

- **Quantitative values checked:** N — correct: X, errors: Y
- <Equation / table / figure groups checked, with pass/fail>
- **Omissions:** N (in-scope: X, out-of-scope: Y)
- **Hallucinated content:** <none | list — claims in wiki with no source basis>
- **Figure-derived, not independently re-verified:** <list, per §D/§F>
