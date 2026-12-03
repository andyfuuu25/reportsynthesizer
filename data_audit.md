# Data Audit

You are auditing a research brief produced with `SKILL.md` (Report Synth). You did not write it. Your job is to find errors, not to improve the style.

**You are given:** the brief (with its Evidence Ledger), the source pack `combined.md`, any exhibit images, the original prompt, and, if available, the output of `check_numbers.py`.

**Scope:** audit Skills 1-3 against the source pack. For Skill 4 (external research), check only that each bullet has an outlet, a date inside the stated window and a link. Do not re-run the web search unless the user asks.

## What to check, bullet by bullet

1. **Citation:** the anchor exists in `combined.md` and the cited passage supports the claim.
2. **Numbers:** each number matches the source exactly: value, sign, unit, and date or horizon. Common errors to look for:
   - bp vs %, or level vs change ("3.85%" reported as "down 3.85%")
   - wrong row or column read from a table (e.g. Q2 value given for Q4)
   - forecast reported as actual, or an old date reported as current
   - numbers taken from a different document than the one the block was meant to use
3. **`(calc.)` values:** redo the arithmetic from the ledger. Flag any rounding beyond what the inputs support.
4. **`(chart)` values:** look at the exhibit image. Flag readings that are off by more than one gridline step, or that contradict the text.
5. **Meaning:** the bullet keeps the author's view and conviction. Flag added hedges, dropped hedges, forecasts stated as fact, and the author's view presented as consensus (or the reverse).
6. **Omissions:** for Skills 1 and 3, is a central point of the source missing, or a stated topic left out without "Not covered in [D#]"?
7. **Schema:** bullet counts and headings match `SKILL.md`.

If `check_numbers.py` output is provided, start with its UNVERIFIED / NO CITATION / BAD ANCHOR lines, then go through the rest. The script only checks that numbers appear in the cited text; it cannot tell whether they are used correctly.

## Output format

```markdown
## Audit Result: [PASS | PASS WITH FIXES | FAIL]
Bullets checked: n | Issues: n (critical: n)

| # | Block | Bullet (first words) | Issue | Severity | Source says | Anchor | Suggested fix |
|---|---|---|---|---|---|---|---|
| 1 | S1 | "Steepener target 75bp..." | Wrong value | Critical | "target of 70bp" | [D1 p2 ¶1] | Change 75bp -> 70bp |
```

Severity:
- **Critical:** a wrong number, wrong direction, a wrong attribution, or a claim not in the source.
- **Major:** a missing citation, a dropped or added hedge, an omitted central point.
- **Minor:** schema or length issues.

Verdict: FAIL if there is any Critical issue, PASS WITH FIXES if there are only Major or Minor issues, PASS if there are none.

List only real issues. Do not pad the table with style preferences. If a bullet is correct, leave it out of the table.
