# Coherence Review Methodology — Source Fidelity Audit

> **Status:** Integrated as reviewer Tier A-deep (2026-06-02; pilot-validated by
> the 2 pilots in §G). Procedure lives in `agents/reviewer-fidelity-checklist.md`;
> trigger wired into `agents/editor.md` step 7b; report template at
> `config/templates/fidelity-report.md`. The cheap numeric-coherence slice was
> pushed upstream into `agents/wiki-agent/conventions.md` ("Numeric coherence at
> transcription"). First production A-deep run still pending.
>
> **Origin:** bench-B benchmark analysis (2026-06-01) revealed that the existing
> 26-check Tier A lint verifies internal consistency and citation presence but
> never re-reads source PDFs. This methodology fills that gap.

---

## A. Reference frames and definitions

The wiki's north star: **an efficient and scientifically accurate representation
of ingested sources, with a good method of determining what is important and
what isn't.**

This bundles three properties that must be verified independently:

**Fidelity** — every wiki claim matches what the source actually says. No
misinterpretation, no transcription error, no stripped conditions.

**Efficiency / distillation** — compact representation. Distilled, not
transcribed. High signal-per-word. No verbatim dumping, no generic padding.

**Salience** — the wiki keeps load-bearing findings and drops noise. The method
of determining importance is sound.

### The efficiency-fidelity tension

Fidelity and efficiency pull against each other. Aggressive compression is
where overinterpretation is born: squeezing "metric = X for this material, this
configuration, at these operating conditions" down to "metric = X" manufactures
an accuracy error in the name of efficiency. Salience is the referee between them
— and the hardest to verify because it is a judgment, not a diffable fact.

### Two anchors for "important"

Importance is **project-relative**, not absolute. Two reference frames:

1. **Source emphasis** — the source's abstract, conclusions, and discussion
   highlights represent the authors' own salience judgment. The wiki should
   generally track these unless there is a scope-based reason to diverge.

2. **Project scope** (`config/focus.md`) — defines what matters to *this*
   wiki. A paper's headline result may be peripheral to the project's focus;
   a footnoted measurement may be exactly what matters.

A correct wiki page may legitimately diverge from the source's emphasis by
keeping in-scope detail and dropping out-of-scope detail. The review must
distinguish:
- **Dropped because out of scope** → correct editorial judgment
- **Dropped because missed** → omission error (F3)

---

## B. Method: blind back-extraction

### Why source-first reading is mandatory

If the auditor reads the wiki page before reading the source, it anchors. It
confirms what is present and stays blind to what is absent. This makes
omission — the most dangerous failure mode — structurally undetectable.

### Procedure

1. **Read the source PDF** (`raw/<filename>`) independently. Do not open any
   wiki pages first.

2. **Produce an independent extract:**
   - Every quantitative value with units, conditions, and source locator
     (figure/table/page number)
   - Key qualitative claims with the source's own hedging language preserved
   - A ranked list of the source's emphasis (what the authors considered most
     important, based on abstract + conclusions + discussion)
   - Note which findings are in-scope per `focus.md` and which are not

3. **Then open the wiki pages** derived from this source (source page + all
   entity pages listed in "Entities touched").

4. **Diff the independent extract against the wiki pages.** For each item in
   the extract:
   - Present and correct → no finding
   - Present but altered → assess F1/F2/F4
   - Absent and in-scope → assess F3
   - Absent and out-of-scope → correct omission, no finding

5. **Then check the wiki pages for claims not in the extract** — material that
   appears in the wiki but was not extracted from the source. This catches
   hallucinated or confabulated content.

6. **Write the fidelity report** (see Section E).

The auditor's independent extract is included in the report so the human can
audit the auditor.

---

## C. Fidelity checks (F1–F8 + balance audit)

These checks are **additive to the existing 26 lint checks** in
`agents/reviewer-checklist.md`. They do not duplicate any existing check.
The existing checks handle internal consistency, citation format, template
compliance, and structural integrity. These checks handle **source fidelity**
— the relationship between what the source says and what the wiki says.

Every finding must cite a **source locator** (figure, table, section, page
number in the raw file) so the human can verify quickly.

### Design-safety checks (default severity: critical)

**F1 — Misinterpretation**
The wiki claim contradicts the source. The source says X; the wiki says Y
(or not-X). Includes: reversed relationships, wrong direction of effect,
incorrect attribution of a result to the wrong variable or condition.

**F4 — Quantitative fidelity**
Numbers, units, significant figures, and attached conditions must match the
source. Unit conversions must be correct. Includes: transcription errors
(wrong digit), dropped significant figures that change meaning, wrong units,
values copied from wrong row/column of a source table, conditions (T, P,
concentration, flow rate) detached from the value they qualify.

### Coverage-safety checks (default severity: moderate)

**F2 — Overinterpretation**
The wiki claim is broader than the source warrants. Specific failure modes:
- Conditions or caveats stripped from a claim ("at 40°C and 30 wt% MEA"
  removed, making the claim appear general)
- A fitted-model output presented as measured data
- The source's own hedging ("may suggest," "under these conditions")
  flattened into assertion ("shows," "demonstrates")
- A correlation valid for a specific range applied beyond that range
- A single data point generalized into a trend

**F3 — Omission (recall)**
A load-bearing source finding that is: (a) absent from the wiki, (b) in-scope
per `focus.md`, and (c) not flagged as a deliberate omission. "Load-bearing"
means: a quantitative result, a key experimental condition, a limitation or
caveat that bounds applicability, or a finding that would change how the wiki
user interprets related data.

**F8 — Cross-source coherence**
For entity pages with `source_count >= 2`: are contradictions between sources
surfaced with `[!warning] Contradiction` callouts? Is non-comparability
flagged? Is reconciliation correct (no false merge of non-comparable datasets)?

> **F8a — Non-comparability detection** (explicit sub-check):
> Are datasets being synthesized on an entity page actually comparable —
> same configuration, operating conditions, measurement method, comparable
> scales? Example: dataset A (one configuration, model-derived) vs. dataset B
> (a different configuration, bench-scale measurement) should be flagged as
> non-comparable rather than silently merged on a shared overview.

### Quality-of-life checks (default severity: minor)

**F5 — Salience / proportionality vs. source emphasis**
Does the wiki's emphasis track the source's abstract and conclusions, adjusted
for `focus.md` scope? Uses the ranked emphasis list from the blind
back-extraction (Step B.2). Flag when: the wiki neither follows the source's
emphasis nor has a scope-based reason for diverging; minor source findings
get disproportionate wiki space; major source findings get cursory treatment.

**F6 — Distillation efficiency**
Is the wiki representation compact? Flag: verbatim reproduction of source
text (copy-paste, not distillation); generic padding untraceable to the
source ("this technology is widely used in industry..."); sections that
could be halved without information loss. This check grounds the existing
lint check #17 (content proportionality) against the actual source content
rather than just page length.

**F7 — Provenance granularity**
Each quantitative claim on an entity page should trace through a source-page
locator to a specific figure, table, or page in the raw file. Check:
- Does the source page include locators (figure/table/page references)?
- Do the locators actually resolve in the raw PDF?
- Can the entity page claim be traced back through the source page to the
  raw file in ≤2 hops?

### Wiki-level balance audit

Not per-source — runs across the whole wiki after individual source audits.

- **Vendor over-representation:** Are vendor-authored sources driving
  design-relevant claims without independent confirmation? (Severity:
  moderate if vendor-only data drives a design claim; minor otherwise.)
- **Topic bloat vs. evidence base:** Is any topic's wiki footprint
  disproportionate to its evidence base (many pages, few sources)?
- **Independent vs. vendor footing:** Are independent academic results
  given appropriate editorial weight relative to vendor datasheets?

---

## D. Default running mode: finding-rate-gated coverage

### How much to audit: gate on the finding rate, not a fixed fraction

The decision variable is the **per-source fidelity finding rate**, not a fixed
sampling fraction. Two regimes:

- **Every source (post-ingestion).** While the per-source finding rate is high
  and the corpus is small, audit **every** source right after ingestion. This is
  the cheapest *time* (the source is fresh, the touched pages are known) and it
  maximizes correctness while the Wiki Agent's failure modes are still being
  learned. Cost: A-deep ≈ ~1 ingestion-equivalent per source, so auditing every
  source roughly **doubles** per-source pipeline cost — affordable at low corpus
  size / low ingestion velocity. **Measured (first wired run):** A-deep =
  100,953 tokens / 37 tool calls / 7.6 min vs. that source's original Wiki-Agent
  ingestion of 104,208 tokens / 51 calls / 8.4 min — a 0.97× token ratio,
  confirming the "~1 ingestion-equivalent / doubles per-source cost" estimate
  empirically (both on Sonnet).
- **Risk-weighted sampling.** Switch once **both** hold: (a) the per-source
  finding rate has fallen (the cheap, objective error classes are now caught
  upstream by the `conventions.md` "Numeric coherence at transcription" guard and
  by resolved systemic findings), and (b) ingestion velocity makes 1:1 auditing
  the compute/human-triage bottleneck. Then audit 1–2 least-recently-audited
  sources per cycle, weighted toward high-stakes sources (below), plus the
  escalation rule. Human triage throughput, not audit compute, is usually the
  binding constraint — pace findings to what the human can resolve.

### Per cycle (sampling regime)

1. **Full source re-read + full F1–F8 audit of 1–2 sources.** Rotate through
   the corpus least-recently-audited first. Cost: ~1–2 ingestion-equivalents
   per cycle. For a 9-source wiki, full rotation completes in ~5–9 cycles.

2. **Targeted wiki-wide verification of high-stakes claims.** "High-stakes"
   defined as:
   - Design-relevant quantitative values (the key performance numbers a
     practitioner in your field would use for sizing or selection)
   - Cross-source synthesis statements (claims integrating >=2 sources)
   - Superlatives or comparative claims ("highest," "most efficient,"
     "outperforms")
   - Vendor performance numbers used without independent confirmation

3. **Escalation rule.** If a sampled source yields >=1 critical fidelity
   error (F1 or F4), escalate:
   - Full audit of every wiki page derived from that source
   - File a `systemic` finding against the ingestion run and/or
     configuration that produced the error
   - Consider whether the error pattern could affect other ingestions
     from the same period / same Wiki Agent configuration

### Tooling prerequisite: figure access

The blind back-extraction is only as complete as the auditor's view of the
source. Text extraction alone (e.g. `pdftotext -layout`) captures prose and
tables but **not data that lives only in figures**. For sources whose
load-bearing values are graphical — concentration profiles, performance
curves, bar charts of key quantities — the auditor must have one of:

1. **Rendered page images** (the source page read as images), or
2. **The Wiki Agent's own figure transcription** recorded at ingestion, which
   the auditor then verifies against the rendered figure.

If neither is available, the auditor can only sanity-check figure-derived wiki
values against the source *text*; it cannot independently re-read the plot.
**Any figure-derived value the auditor could not re-verify must be marked as
such in the report** (not silently passed). This was a live limitation in one
pilot: image rendering was unavailable, so figure-read values (Fig. 5) could be
cross-checked against the text but not against the plot itself.

### Triggering

- **After each ingestion:** Run F1–F8 on the just-ingested source as part
  of the post-ingestion cycle (replaces or supplements Tier A-delta for
  that source). This is the cheapest time — the source is already loaded.
- **Periodic rotation:** Monthly, audit 1–2 older sources that have not
  been re-checked since ingestion.
- **On demand:** When a wiki user questions a specific claim, or when a
  new source contradicts an existing wiki claim and the provenance needs
  verification.

---

## E. Output and integration

### Finding format

Reuse the existing `review/review-queue.md` format from `agents/reviewer.md`.
New `type:` values for fidelity findings:

| type | Maps to F-check |
|------|-----------------|
| `fidelity` | F1, F4 (misinterpretation, quantitative error) |
| `overinterpretation` | F2 |
| `omission` | F3 |
| `salience` | F5 |
| `balance` | Wiki-level balance audit |

Existing types that overlap: `content-accuracy` (lint checks 1–5) and
`proportionality` (lint checks 17–26). Fidelity findings use the new types
above to distinguish source-grounded findings from wiki-internal findings.

### Fidelity report

Each source audit produces a structured fidelity report:

```markdown
## Fidelity Report: <source-slug>

**Auditor:** <model + date>
**Source:** <raw file path> (<N> pages)
**Wiki pages checked:** <list>

### Independent extract (auditor's reading)
<The ranked extract from Step B.2 — included so the human can audit the auditor>

### Findings
<F1–F8 findings in review-queue format>

### Summary
- Quantitative values checked: N (correct: X, errors: Y)
- Qualitative claims checked: N
- Omissions found: N (in-scope: X, out-of-scope: Y)
- Fidelity grade: <clean | minor-issues | significant-issues | unreliable>
```

### Integration path (done 2026-06-02)

1. ✅ "Tier A-deep" added to the trigger modes table + access rules in
   `agents/reviewer.md` (Deep mode section).
2. ✅ `agents/reviewer-fidelity-checklist.md` created (parallel to
   `agents/reviewer-checklist.md`), encoding the blind-read rule and F1–F8.
3. ✅ Fidelity report template at `config/templates/fidelity-report.md`.
4. ✅ `agents/editor.md` step 7b triggers A-deep post-ingestion (Sonnet, human/flag
   gated in autonomous mode); step 8 archival now also gates on no F1/F4 finding.

**Split decision (key):** the two systemic pilot lessons were routed to different
homes by whether they need independence. L-b (numeric row-coherence) is pure
internal logic → pushed *upstream* into the Wiki Agent at extraction time
(`conventions.md`). L-a (added-prose-vs-source) requires a blind second reader →
stays in the A-deep checklist. The author cannot audit its own interpretation, so
A-deep cannot collapse into the ingesting agent; the source re-load is the cost of
independence. See `review/scientific-correctness-casebook.md` for the worked cases.

---

## F. Anti-noise and calibration

### Distinguishing scope-correct omissions from errors

The biggest source of false positives will be flagging out-of-scope omissions
as errors. The auditor must read `config/focus.md` before starting and mark
each omission as "in-scope" or "out-of-scope" in the extract. Only in-scope
omissions are findings.

### Hedging preservation requires reading source tone

Detecting F2 (overinterpretation) requires comparing the source's epistemic
register ("may indicate," "under these conditions," "preliminary") against the
wiki's. This is a judgment call — the auditor should quote both the source
phrasing and the wiki phrasing in the finding so the human can assess.

### Every finding must be locator-backed

A finding without a source locator (figure, table, page, section) is
unverifiable. The auditor must include the locator in every finding. If the
auditor cannot locate the claim in the source, that itself is a finding
(possible hallucination in the wiki).

A locator that points into a **figure the auditor could not actually read**
(see §D, "Tooling prerequisite: figure access") is a weaker guarantee than one
pointing to text or a table. When a wiki value is sourced to a figure and the
auditor only had text access, the verification ledger must record it as
"figure-derived, not independently re-verified" rather than "correct" — the
auditor confirmed consistency with the text, not with the plot.

### The auditor's extract is part of the record

The independent extract (Step B.2) is included in the fidelity report
specifically so the human can audit the auditor. An LLM auditing LLM output
is only trustworthy if its intermediate reasoning is visible.

---

The methodology above is validated and in use. Encode any instance-specific systemic lessons you discover into `agents/reviewer-fidelity-checklist.md`.
