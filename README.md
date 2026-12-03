# Report Synthesizer
### **Synopsis:**

**System Overview**
This is a universal three-stage research pipeline that automates financial data parsing, extraction, and auditing: **Parse -> Synthesize -> Audit**. Instead of asking one AI to read, extract, verify, and write all at once, the workflow breaks the task into specialized steps to eliminate mistakes.
This pipeline utilizes a modular design. Rather than relying on a rigid, linear template, analysts can treat the skill library as discrete blocks. The skills library dynamically calls upon specific skills, parameterizes them on the fly, and stacks them into a presentation layer.

```
PDFs / DOCX / PPTX ──> parse_sources.py ──> combined.md (+ exhibit PNGs)
                                                 │
                            SKILL.md + prompt ───┤──> brief.md (with Evidence Ledger)
                                                 │
            check_numbers.py (instant, local) ───┤──> flagged bullets
                    data_audit.md (2nd LLM) ─────┘──> audit table -> fix -> final brief
```

**Repository**

| File | Purpose |
|---|---|
| `SKILL.md` | The synthesis prompt: persona, accuracy rules, EEDP workflow, Skills 1-4, brief layout |
| `scripts/parse_sources.py` | Converts source files into one anchored, LLM-ready `combined.md` |
| `scripts/check_numbers.py` | Checks every number in the brief against the passage it cites |
| `data_audit.md` | Prompt for the second-model audit (DeepSeek or any other model) |

**Modular Skill Library**

* Skill 1 (Textual Synthesis): Condenses multi-page reports into 6 high-density, quantitative bullet points detailing the core structural thesis.
* Skill 2 (Exhibit Interpretation): Interprets named graphs and/or tables, using the caption, data tables, text references and (optionally) the chart image itself.
* Skill 3 (User-Directed Summary): Ingests analyst-specified key topics and pulls out verbatim parameters to map asset-class implications and macro transmission paths.
* Skill 4 (External Intelligence Sync): Executes targeted, date-bounded online sweeps across primary sources and verified financial media, clustering findings into structural market themes.

**The Prompting Principles**

* EEDP Framework (Expose, Extract, Determine, Present): The model locates the passage (Expose), records the exact phrase and anchor (Extract), and reconciles units, horizons and conflicts (Determine) before writing (Present) (**Srivastava et al., 2024**). This evidence is kept as a compact **Evidence Ledger** table at the end of the brief rather than verbatim paragraphs in the body. This keeps the grounding step, uses far fewer tokens and gives the auditor something to check.
* Decentralized Markdown Schema Prompting: Rigid, empty target output templates are nested inside each skill block using fenced Markdown code blocks. This leverages the model's pattern-completion traits to enforce an identical, predictable layout every week while letting skills be stacked or re-ordered (**Shin et al., 2024**).
* Anchored citations: every paragraph in the source pack carries an ID like `[D1 p4 ¶3]`, and every bullet must end with one. This turns "is this number right?" from a reading exercise into a lookup, for both the script and the auditor.

---

## General Procedure

**0. One-time setup**
```bash
pip install pymupdf markitdown
```

**1. Parse the sources** (replaces the MarkItDown + PowerShell concatenation step)
```bash
python scripts/parse_sources.py ./sources/ -o parsed --images
```
- Works on Windows, macOS and Linux. Accepts a folder or a list of files: PDFs are parsed natively; DOCX/PPTX/XLSX/HTML go through MarkItDown.
- `--pages 1-12` limits the page range. `--keep-disclosures` keeps the disclosure appendix (dropped by default). `--no-tables` is faster on long text-only reports.
- The console prints the token estimate and any warnings (e.g. scanned pages that need OCR).

Compared with the old step, the parser:
- keeps file boundaries and adds page/paragraph anchors, so citations can be checked;
- reads two-column layouts in the right order instead of interleaving lines across columns;
- outputs tables as real markdown tables instead of one cell per line;
- builds an exhibit index and (with `--images`) renders exhibit pages to PNG, so the model can read the chart, not just its title;
- strips running headers/footers, page numbers and the disclosure appendix (on a typical sell-side note this cuts tokens by roughly half or more).

**2. Synthesize**
Upload `SKILL.md`, `parsed/combined.md`, any `parsed/exhibits/*.png` you want interpreted, and your prompt (templates below). Save the output as `brief.md`.

**3. Mechanical check** (seconds, no LLM)
```bash
python scripts/check_numbers.py brief.md parsed/combined.md
```
Each bullet is marked OK / UNVERIFIED / NO CITATION / BAD ANCHOR. Derived numbers tagged `(calc.)` and chart readings tagged `(chart)` are left for the LLM audit.

**4. Cross-validation (DeepSeek or another model)**
1) Upload `data_audit.md`, `brief.md`, `parsed/combined.md`, exhibit images, the original prompt and the `check_numbers.py` output. Prompt: *"Read data_audit.md and follow it exactly."*
2) Fix every Critical and Major issue in the audit table (manually, or by pasting the table back into the synthesis chat).
3) Copy the final brief into a Google Doc for formatting. The Evidence Ledger can stay as an appendix or be deleted.

---

## Prompting Instructions/Templates

Documents can be referred to by file name or by their ID in the source pack (`D1`, `D2`, ...).

Skill 1 Template:

| Apply **Skill 1: "summarize_text"** to `D1` (`insert document name`), pages `x-y` (optional). |
| :---- |

Skill 2 Template:

| Apply **Skill 2: "figure_interpretations"** to `D1` for "Exhibit 4" and "Exhibit 7". |
| :---- |

Skill 3 Template:

| Apply **Skill 3: "humaninput_summary"** to `D1`. Key topics, in priority order: (topic 1); (topic 2); (topic 3). |
| :---- |

Skill 4 Template:

| Apply **Skill 4: "external_research"**. **Topic:** "insert topic". **Window:** YYYY-MM-DD to YYYY-MM-DD (default: last 7 days). |
| :---- |

Short form (also accepted):
```
S1 D1 pp.3-8
S2 D2 "Exhibit 4", "Exhibit 7"
S3 D1 topics: Fed path; IG spreads; USD
S4 "China property credit" 2026-11-25..2026-12-02
```
Add `no ledger` to any request to drop the Evidence Ledger appendix.

---

**Works Cited:**

- Shin, Donghun & Li, Xigui & Li, Hui & Shi, Shaojie & Chen, Kaitao & Fu, Daocheng. (2024). Prompt Engineering and Format on LLMs in the Financial Domain. 10.13140/RG.2.2.17057.11365.
- Srivastava, P., Malik, M., Gupta, V., Ganu, T., & Roth, D. (2024). Evaluating LLMs' Mathematical Reasoning in Financial Document Question Answering [Conference paper]. *Findings of the Association for Computational Linguistics ACL 2024*, 3853–3878. https://www.microsoft.com/en-us/research/publication/evaluating-llms-mathematical-reasoning-in-financial-document-question-answering/
