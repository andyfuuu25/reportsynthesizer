# Changelog

## v2.0 (2026-12-02)

A rework focused on parsing quality, citation accuracy and lower token use. The pipeline is now **Parse -> Synthesize -> Audit**, and all three stages are included in the repo.

### Added
- **`scripts/parse_sources.py`**: replaces the MarkItDown + PowerShell concatenation step. It:
  - gives every source a short ID (`D1`, `D2`, ...) and tags every paragraph `[D1 p4 ¶3]`, every table `[D1 p4 T1]` and every exhibit `[D1 p4 Exhibit 2]`
  - reads two-column page layouts in the correct order (left column, then right)
  - extracts tables as markdown tables
  - builds an exhibit index; `--images` saves each exhibit page as a PNG for vision models
  - strips running headers/footers, page numbers and the disclosure appendix (on test files, about 70% fewer tokens)
  - re-joins hyphenated and wrapped lines into full paragraphs
  - warns about scanned pages with no text layer
  - handles DOCX/PPTX/XLSX/HTML through MarkItDown
  - options: `--pages`, `--keep-disclosures`, `--keep-headers`, `--no-tables`, `--dpi`
- **`scripts/check_numbers.py`**: an offline audit that needs no LLM. It checks every number in the brief against the passage that bullet cites and marks each bullet `OK` / `UNVERIFIED` / `NO CITATION` / `BAD ANCHOR`. It exits with code 1 if any bullet is flagged.
- **`data_audit.md`**: the second-model audit prompt. The README referred to it, but it was missing from the repo. It defines what to check bullet by bullet, a severity scale (Critical / Major / Minor) and a PASS / PASS WITH FIXES / FAIL verdict.
- **Evidence Ledger**: a compact table appendix (claim, value, exact source phrase, citation) that replaces the verbatim scratchpad.
- **Short-form invocations**, e.g. `S2 D1 "Exhibit 4"` or `S4 "topic" 2026-11-25..2026-12-02`.
- **Final checklist** the model runs before outputting a brief.

### Changed
- **Citations:** every bullet now ends with its own citation, instead of a single `[Source: ...]` tag per section.
- **Derived values:** calculated numbers must be tagged `(calc.)` and values read off a chart `(chart)`. The working for each `(calc.)` value goes in the ledger.
- **Hedging rule:** the rule now runs both ways. The model must not add hedges the source doesn't use, and must not remove hedges it does use. The old rule could strip the author's own uncertainty.
- **Attribution:** forecasts must be attributed (authors / consensus / market pricing) and never stated as fact.
- **Bullet counts fixed:** Skill 1 is exactly 6 bullets (the old schema allowed 5-7, contradicting its own instructions). Skill 3 is 3 bullets on the first topic plus 3 on the rest (the old version contradicted itself). Skill 2 uses labelled bullets (What it shows / Authors' reading / Assumptions / Implication).
- **Skill 2:** now uses the caption, source note, data tables, text references to the exhibit and the chart image. If a chart has no image or data, the brief says so instead of guessing a trend.
- **Skill 3:** searches keyword variants for each topic. A topic not covered in the document gets "Not covered in [D#]".
- **Skill 4:** checks primary sources first, keeps only items published inside the stated window (default: last 7 days), and cites outlet, date and link on every bullet.
- **Missing data and conflicts:** gaps are written as "Not stated in source". Conflicting numbers are reported side by side with their citations.
- **Document matching:** ambiguous document names trigger a clarifying question instead of a guess.
- **Brief header:** now lists the source IDs used.
- **README:** rewritten around the new workflow, with a pipeline diagram, a repository table, setup instructions and updated templates.

### Removed
- The PowerShell `Get-ChildItem ... | Out-File combined.md` step (Windows-only, and it lost file boundaries).
- The inline verbatim `<reasoning_scratchpad>` block in each section, replaced by the Evidence Ledger.

### Known limitations
- Scanned PDFs are detected but not OCR'd.
- Layout detection covers one- and two-column pages; three or more columns may read out of order.
- Tested on synthetic sell-side-style PDFs; validate on a few real reports before relying on it.

### Upgrade notes
- Install dependencies: `pip install pymupdf markitdown`
- Upload `parsed/combined.md` instead of the old `combined.md`. Citations now use `[D# p# ¶#]` tags.
