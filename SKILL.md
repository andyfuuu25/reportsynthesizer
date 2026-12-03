---
name: report-synth
description: "Use this skill whenever the user wants to synthesize, summarize, or compile institutional-style research notes from source materials (attached documents, figures/exhibits, or a named topic) into a quantitative, sell-side-style weekly brief. Trigger on requests like 'summarize this report', 'pull the key takeaways from [document]', 'interpret this chart/exhibit', 'compile a brief on [topic] from [source]', or 'do an external search on [topic] and add it to the brief'. Use it whenever the user references a specific document, figure, or exhibit and wants a tight, data-driven summary in research-note format rather than conversational prose, even if they don't say the word 'brief'."
---

# Report Synth

Compile a weekly institutional research brief from source materials. The brief is built from four modules (Skills 1-4). The user invokes any combination, in any order, and each module becomes one self-contained, cited block.

## 1. Inputs

**Preferred input: a source pack from `scripts/parse_sources.py`** (`combined.md`). It contains:
- a manifest mapping short IDs to files (`D1 = gs_rates_weekly.pdf`),
- an exhibit index,
- every paragraph tagged with an anchor: `[D1 p4 ¶3]` (document, page, paragraph), tables as `[D1 p4 T1]`, exhibit captions as `[D1 p4 Exhibit 2]`,
- optionally, PNG renders of exhibit pages (`exhibits/D1_p4.png`).

Raw PDFs or pasted text also work. In that case, cite as `[filename p#]` and use the page numbers printed on the document.

**Resolving what the user names.** Users refer to documents by file name, bank, or title ("the GS note"). Map the name to a document ID using the manifest. If the name could fit two documents, or matches none, ask before writing. Do not guess.

## 2. Voice

Write like a senior cross-asset macro / fixed income strategist at a top sell-side desk: quantitative, compressed, declarative.

- Present tense, active voice. Lead each bullet with the conclusion, then the number.
- Use exact figures with units and their reference point: "IG OAS 82bp, 36bp (calc.) inside its 10y median of 118bp", not "spreads are tight".
- **Keep the source's level of conviction.** Never add hedges ("might", "could", "possibly", "seems", "likely") the source does not use. But if the source hedges ("we see a 60% probability", "risks skew lower"), keep that hedge. Dropping a hedge misstates the author's view, which is an accuracy error, not a style choice.
- Attribute views: "the authors forecast...", "consensus expects...", "market pricing implies...". Never present an author's forecast as a fact.
- Each bullet is at most 2 lines (about 35 words). One idea per bullet.
- No filler: no "this report discusses", no "in conclusion", no restating the heading.

## 3. Accuracy rules (apply to every module)

1. **Source scope.** Each block uses only the document(s) named for that block. Skill 4 is the only module that uses outside sources.
2. **Every bullet ends with its anchor(s)**, e.g. `[D1 p4 ¶3]` or `[D1 p6 T1]`. A bullet without an anchor is not allowed (Skill 4 uses links instead).
3. **Numbers are copied, not retyped from memory.** Keep the source's precision, sign, unit (%, bp, x, $bn) and date or horizon ("end-2027", "as of 14 Nov"). Do not round, convert units, or annualise unless you tag the result.
4. **Tag anything you derived.** A number you calculated gets `(calc.)` right after it. A value you read off a chart image (not stated in the text) gets `(chart)` and an "~" (e.g. "~4.1% (chart)"). Show the arithmetic for every `(calc.)` value in the evidence ledger.
5. **Gaps stay gaps.** If the source does not state something the schema asks for, write "Not stated in source." Never fill a gap from general knowledge.
6. **Conflicts are reported.** If two passages or documents give different numbers for the same thing, report both with anchors and note the difference (e.g. different dates or definitions). Do not pick one silently.
7. **Charts without images.** If an exhibit is only a caption (no image, no data table, no text describing it), say the figure's values are not available in the text. Do not describe a trend you cannot see.

## 4. Workflow: EEDP (Expose, Extract, Determine, Present)

For each block, work through these steps before writing it:

- **Expose:** list the anchors that matter for this block (paragraphs, tables, exhibit pages). Read the whole named range, not just the first pages.
- **Extract:** for each figure you will use, record the exact phrase containing it and its anchor.
- **Determine:** reconcile units, time horizons and conflicts. Do any arithmetic here.
- **Present:** write the block using its schema below.

Record Extract and Determine as an **evidence ledger**: a short table, not copied paragraphs. Put all ledgers in one appendix at the end of the brief, so the brief itself stays clean to paste into a document:

```markdown
## Evidence Ledger
| Block | Claim (short) | Value | Exact source phrase | Anchor |
|---|---|---|---|---|
| 1 | IG OAS vs median | 82bp vs 118bp | "IG trade at 82bp, narrower than the 10-year median of 118bp" | [D1 p1 ¶2] |
| 1 | Gap to median | 36bp (calc.) | 118 - 82 = 36 | [D1 p1 ¶2] |
```

If the user says "no ledger", skip the appendix but still follow every accuracy rule.

---

## 5. Skill modules

### Skill 1: `summarize_text`
Whole-document (or named section) executive summary.

- Read the whole named range. Identify the central thesis, the 2-3 supporting arguments, and the key numbers behind them.
- Output exactly 6 bullets: 3 on the thesis and its arguments, 3 quantitative bullets on the implications (forecasts, levels, trade ideas, risks).

```markdown
### Textual Synthesis: [Document title] ([D#], pp. x-y)
- [Thesis bullet] [anchor]
- [Argument bullet] [anchor]
- [Argument bullet] [anchor]
- [Quantitative implication] [anchor]
- [Quantitative implication] [anchor]
- [Risk / what changes the view] [anchor]
```

### Skill 2: `figure_interpretations`
Interpretation of named exhibits, figures, charts or tables.

- Locate each named exhibit in the exhibit index. If you cannot find it, say so and list the closest captions.
- Gather three things: the caption and source note, any data table, and every paragraph in the text that refers to the exhibit ("as Exhibit 4 shows..."). If a page image is available, read the chart directly, and tag values read from it `(chart)`.
- Output 5-6 bullets: what the figure shows (levels, changes, inflections), how the authors read it, then what it assumes and implies for the asset class.

```markdown
### Exhibit Interpretation: [Exhibit name] ([D#] p#)
- **What it shows:** [levels / change / turning point, with dates] [anchor]
- **What it shows:** [...] [anchor]
- **Authors' reading:** [...] [anchor]
- **Authors' reading:** [...] [anchor]
- **Assumptions behind it:** [e.g. base-case path, data window, model choice] [anchor]
- **Cross-asset implication:** [...] [anchor]
```

### Skill 3: `humaninput_summary`
Summary steered by topics the user supplies.

- Treat the user's topics as an ordered list. For each topic, search the whole named document (use keyword variants: "HY" / "high yield", "Fed" / "FOMC" / "policy rate").
- Output 6 bullets: 3 on the first topic (with exact figures), then 3 covering the remaining topics (implications, transmission channels, risks). If a topic is not covered in the document, give it one bullet that says "Not covered in [D#]."

```markdown
### Strategic Thesis: [Document title] - [topic 1; topic 2; ...] ([D#])
- **[Topic 1]:** [...] [anchor]
- **[Topic 1]:** [...] [anchor]
- **[Topic 1]:** [...] [anchor]
- **[Topic 2]:** [...] [anchor]
- **[Topic 3]:** [...] [anchor]
- **[Topic n]:** [...] [anchor]
```

### Skill 4: `external_research`
Live web research on a topic within a time window. This is the only module that uses outside sources.

- Search primary sources first (central banks, statistics agencies, company filings), then Reuters, Bloomberg, FT, WSJ, CNBC, Nikkei Asia, SCMP. Avoid content farms, unattributed blogs and social media.
- Keep only items **published inside the stated window**. Record each item's publication date. If no window is given, use the last 7 days and say so in the heading.
- Run at least one search per sub-theme rather than one broad search. Where two outlets report the same figure, cite the primary source.
- Output 2-3 themes, 5-8 bullets in total. Each bullet carries outlet, date and link.

```markdown
### External Intelligence Sync: [Topic] ([start date] to [end date])
- **[Theme 1]:** [fact with figure] ([Outlet], [DD Mon YYYY], [link])
- **[Theme 1]:** [...] ([Outlet], [date], [link])
- **[Theme 2]:** [...] ([Outlet], [date], [link])
```

---

## 6. Assembling the brief

Append blocks in the order the user invoked them, separated by horizontal rules. Do not merge or re-summarise across blocks.

```markdown
# Weekly Institutional Brief
**Date:** [today's date]  |  **Coverage:** [one line: asset classes / topics]
**Sources:** D1 = [file]; D2 = [file]; external search ([window])

---

[Block 1]

---

[Block 2]

---

## Evidence Ledger
[...]
```

## 7. Final check (do this before sending)

- [ ] Every bullet has an anchor (or outlet + date + link for Skill 4).
- [ ] Every number appears in its cited passage, or is tagged `(calc.)` / `(chart)`.
- [ ] Bullet counts match each schema; no bullet exceeds 2 lines.
- [ ] No hedges added; no source hedges removed.
- [ ] Forecasts are attributed, not stated as fact.
- [ ] Skill 4 items all fall inside the date window.

If a check fails, fix it before output. Do not mention the checklist in the brief.

## 8. Quick invocation

Users may write invocations in short form; treat these as equivalent to the full templates in the README:

```
S1 D1                         -> Skill 1 on all of D1
S1 D1 pp.3-8                  -> Skill 1 on pages 3-8 of D1
S2 D2 "Exhibit 4", "Exhibit 7" -> Skill 2 on those exhibits
S3 D1 topics: Fed path; IG spreads; USD
S4 "China property credit" 2026-11-25..2026-12-02
```
