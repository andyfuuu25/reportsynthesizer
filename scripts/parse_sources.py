#!/usr/bin/env python3
"""
parse_sources.py - turn research PDFs (and Office/HTML files) into one
LLM-ready markdown file with stable citation anchors.

Replaces the old "MarkItDown each file, then concatenate in PowerShell" step.

What it does that the old step did not:
  * Keeps file boundaries: each source gets a short id (D1, D2, ...) and every
    page / paragraph gets an anchor like [D1 p4 ¶3], so the model can cite
    exactly and the audit can check the citation.
  * Reads two-column sell-side layouts in the right order (left column, then
    right column) instead of interleaving lines across columns.
  * Extracts tables as markdown tables (and removes their text from the prose
    so numbers are not duplicated or scrambled).
  * Detects exhibit / figure / chart / table captions and builds an exhibit
    index; optionally renders the page of each exhibit to PNG so a vision
    model can read the chart itself, not just the caption.
  * Strips running headers/footers and the disclosure appendix (often 30-50%
    of a sell-side PDF's tokens and never useful for the brief).
  * Re-joins hyphenated and wrapped lines into real paragraphs.
  * Warns about scanned pages that have no text layer (need OCR).

Usage:
  pip install pymupdf markitdown        # markitdown only needed for non-PDFs
  python parse_sources.py report1.pdf report2.pdf -o parsed/
  python parse_sources.py ./sources/ -o parsed/ --images      # + exhibit PNGs
  python parse_sources.py a.pdf --pages 1-12 --keep-disclosures

Outputs (in the -o folder):
  combined.md     everything, with manifest + anchors  -> upload this
  exhibits.md     exhibit index only (id, caption, page)
  exhibits/*.png  page renders of exhibit pages (with --images)
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

try:
    import pymupdf  # PyMuPDF >= 1.24
except ImportError:  # older installs
    try:
        import fitz as pymupdf  # type: ignore
    except ImportError:
        sys.exit("PyMuPDF is required: pip install pymupdf")

PDF_EXT = {".pdf"}
OTHER_EXT = {".docx", ".pptx", ".xlsx", ".xls", ".html", ".htm", ".md", ".txt", ".csv"}

CAPTION_RE = re.compile(
    r"^\s*(Exhibit|Figure|Fig\.|Chart|Table|Graph)\s*([0-9]+[A-Za-z]?)\s*[:.\-–—|]?\s*(.*)",
    re.IGNORECASE,
)
SOURCE_LINE_RE = re.compile(r"^\s*(Source|Sources|Note|Notes)\s*:", re.IGNORECASE)
DISCLOSURE_RE = re.compile(
    r"^\s*(disclosure appendix|important disclosures|analyst certification|"
    r"general disclosures|disclosures|legal disclaimer|important information)\s*$",
    re.IGNORECASE,
)
PAGE_NUM_RE = re.compile(r"^\s*(page\s*)?\d{1,3}(\s*(of|/)\s*\d{1,3})?\s*$", re.IGNORECASE)


@dataclass
class Exhibit:
    doc_id: str
    page: int
    kind: str
    number: str
    title: str
    source_note: str = ""
    image: str = ""


@dataclass
class DocResult:
    doc_id: str
    path: Path
    pages_total: int = 0
    pages_kept: int = 0
    body: list[str] = field(default_factory=list)
    exhibits: list[Exhibit] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- helpers --
def parse_page_range(spec: str | None, n: int) -> list[int]:
    if not spec:
        return list(range(n))
    out: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a) - 1, min(int(b), n)))
        elif part:
            out.add(int(part) - 1)
    return sorted(p for p in out if 0 <= p < n)


def norm_line(s: str) -> str:
    """Normalise a line for header/footer comparison (ignore digits)."""
    return re.sub(r"\d+", "#", s.strip().lower())


def join_lines(lines: list[str]) -> str:
    """Join wrapped lines into one paragraph, repairing hyphenation."""
    text = ""
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        if text.endswith("-") and ln[:1].islower():
            text = text[:-1] + ln
        elif text:
            text += " " + ln
        else:
            text = ln
    text = text.replace("­", "")              # soft hyphens
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def rect_overlap(a, b) -> float:
    """Fraction of rect a covered by rect b."""
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    area = (a[2] - a[0]) * (a[3] - a[1]) or 1
    return (x1 - x0) * (y1 - y0) / area


def table_to_md(tab) -> str | None:
    """Convert a PyMuPDF table to markdown; skip degenerate 'tables'."""
    try:
        rows = tab.extract()
    except Exception:
        return None
    rows = [[(c or "").replace("\n", " ").strip() for c in r] for r in rows]
    rows = [r for r in rows if any(r)]
    if len(rows) < 2 or max(len(r) for r in rows) < 2:
        return None
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    # drop fully empty columns
    keep = [i for i in range(width) if any(r[i] for r in rows)]
    rows = [[r[i] for i in keep] for r in rows]
    if len(keep) < 2:
        return None
    esc = lambda c: c.replace("|", "\\|")
    md = ["| " + " | ".join(esc(c) for c in rows[0]) + " |",
          "|" + "---|" * len(keep)]
    md += ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows[1:]]
    return "\n".join(md)


# ------------------------------------------------------- layout ordering --
def order_blocks(blocks, page_width):
    """
    Reading order for 1- or 2-column pages.
    Full-width blocks act as separators; between separators, read the left
    column top-to-bottom, then the right column.
    """
    mid = page_width / 2
    tol = page_width * 0.04
    blocks = sorted(blocks, key=lambda b: (round(b["bbox"][1], 1), b["bbox"][0]))
    out, band_l, band_r = [], [], []

    def flush():
        out.extend(sorted(band_l, key=lambda b: b["bbox"][1]))
        out.extend(sorted(band_r, key=lambda b: b["bbox"][1]))
        band_l.clear(); band_r.clear()

    for b in blocks:
        x0, _, x1, _ = b["bbox"]
        if x1 <= mid + tol:
            band_l.append(b)
        elif x0 >= mid - tol:
            band_r.append(b)
        else:  # spans the middle -> full width
            flush()
            out.append(b)
    flush()
    return out


# -------------------------------------------------------------- PDF path --
def find_running_lines(doc, pages: list[int]) -> set[str]:
    """Lines that repeat in the top/bottom margin on many pages."""
    if len(pages) < 3:
        return set()
    counts: Counter[str] = Counter()
    for pno in pages:
        page = doc[pno]
        h = page.rect.height
        seen = set()
        for b in page.get_text("dict")["blocks"]:
            if b.get("type") != 0:
                continue
            y0, y1 = b["bbox"][1], b["bbox"][3]
            if y1 > h * 0.10 and y0 < h * 0.90:
                continue
            for ln in b["lines"]:
                t = "".join(s["text"] for s in ln["spans"]).strip()
                if t:
                    seen.add(norm_line(t))
        counts.update(seen)
    threshold = max(3, int(len(pages) * 0.5))
    return {t for t, c in counts.items() if c >= threshold}


def parse_pdf(path: Path, doc_id: str, args, img_dir: Path | None) -> DocResult:
    res = DocResult(doc_id, path)
    doc = pymupdf.open(path)
    res.pages_total = doc.page_count
    pages = parse_page_range(args.pages, doc.page_count)
    running = set() if args.keep_headers else find_running_lines(doc, pages)

    for pno in pages:
        page = doc[pno]
        pnum = pno + 1
        d = page.get_text("dict")
        text_blocks = [b for b in d["blocks"] if b.get("type") == 0]

        # --- scanned page check
        if not any(s["text"].strip() for b in text_blocks for ln in b["lines"] for s in ln["spans"]):
            if page.get_images():
                res.warnings.append(f"p{pnum}: no text layer (scanned?) - needs OCR, skipped")
            continue

        # --- disclosure cut-off
        if not args.keep_disclosures:
            first_lines = []
            for b in sorted(text_blocks, key=lambda b: b["bbox"][1])[:4]:
                for ln in b["lines"][:2]:
                    first_lines.append("".join(s["text"] for s in ln["spans"]))
            if any(DISCLOSURE_RE.match(t) for t in first_lines) and pnum > 1:
                res.warnings.append(f"p{pnum}+: disclosure appendix dropped (use --keep-disclosures to keep)")
                break

        # --- tables
        table_rects, table_mds = [], []
        if not args.no_tables:
            try:
                for tab in page.find_tables().tables:
                    md = table_to_md(tab)
                    if md:
                        table_rects.append(tuple(tab.bbox))
                        table_mds.append((tab.bbox[1], md))
            except Exception as e:  # find_tables can fail on odd pages
                res.warnings.append(f"p{pnum}: table detection failed ({e.__class__.__name__})")

        # --- prose blocks (minus tables, headers/footers, bare page numbers)
        items = []  # (y, kind, payload)
        for b in order_blocks(text_blocks, page.rect.width):
            if any(rect_overlap(b["bbox"], r) > 0.5 for r in table_rects):
                continue
            lines = []
            for ln in b["lines"]:
                t = "".join(s["text"] for s in ln["spans"])
                if not t.strip():
                    continue
                if norm_line(t) in running or PAGE_NUM_RE.match(t):
                    continue
                lines.append(t)
            if lines:
                items.append(("text", lines))

        # place tables after the prose that precedes them vertically
        page_out: list[str] = []
        para_no = 0
        pending_tables = sorted(table_mds)
        exhibit_on_page = False
        tno = 0
        for kind, lines in items:
            para = join_lines(lines)
            if not para:
                continue
            m = CAPTION_RE.match(para)
            if m:
                exhibit_on_page = True
                title = m.group(3).strip()
                ex = Exhibit(doc_id, pnum, m.group(1).title().rstrip("."), m.group(2), title[:200])
                res.exhibits.append(ex)
                page_out.append(f"\n**[{doc_id} p{pnum} {ex.kind} {ex.number}]** {title}")
                if ex.kind == "Table" and pending_tables:  # put the table under its caption
                    tno += 1
                    page_out.append(f"[{doc_id} p{pnum} T{tno}]\n{pending_tables.pop(0)[1]}\n")
                continue
            if SOURCE_LINE_RE.match(para) and res.exhibits and res.exhibits[-1].page == pnum \
                    and not res.exhibits[-1].source_note:
                res.exhibits[-1].source_note = para[:200]
            para_no += 1
            page_out.append(f"[{doc_id} p{pnum} ¶{para_no}] {para}")
        for _, md in pending_tables:  # uncaptioned tables go at the end of the page
            tno += 1
            page_out.append(f"\n[{doc_id} p{pnum} T{tno}]\n{md}")

        # --- render exhibit page for vision models
        if img_dir and exhibit_on_page:
            png = img_dir / f"{doc_id}_p{pnum}.png"
            page.get_pixmap(dpi=args.dpi).save(png)
            for ex in res.exhibits:
                if ex.page == pnum and ex.doc_id == doc_id:
                    ex.image = f"exhibits/{png.name}"

        if page_out:
            res.pages_kept += 1
            res.body.append(f"\n### {doc_id} · page {pnum}\n")
            res.body.extend(page_out)
    doc.close()
    return res


# ---------------------------------------------------------- other files --
def parse_other(path: Path, doc_id: str) -> DocResult:
    res = DocResult(doc_id, path, pages_total=1, pages_kept=1)
    if path.suffix.lower() in {".md", ".txt"}:
        text = path.read_text(encoding="utf-8", errors="replace")
    else:
        try:
            from markitdown import MarkItDown
        except ImportError:
            res.warnings.append("markitdown not installed - skipped (pip install markitdown)")
            return res
        text = MarkItDown().convert(str(path)).text_content
    para_no = 0
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if not block:
            continue
        if block.startswith("|") or block.startswith("#"):
            res.body.append(block)  # keep tables / headings intact
            continue
        m = CAPTION_RE.match(block)
        if m:
            res.exhibits.append(Exhibit(doc_id, 1, m.group(1).title(), m.group(2), m.group(3)[:200]))
        para_no += 1
        res.body.append(f"[{doc_id} p1 ¶{para_no}] {join_lines(block.splitlines())}")
    return res


# ------------------------------------------------------------------ main --
def collect(inputs: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in PDF_EXT | OTHER_EXT)
        elif p.exists():
            files.append(p)
        else:
            print(f"! not found: {p}", file=sys.stderr)
    return files


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+", help="files and/or folders")
    ap.add_argument("-o", "--out", default="parsed", help="output folder (default: parsed)")
    ap.add_argument("--pages", help="page range for PDFs, e.g. 1-10,14")
    ap.add_argument("--images", action="store_true", help="render exhibit pages to PNG")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--keep-disclosures", action="store_true")
    ap.add_argument("--keep-headers", action="store_true", help="keep running headers/footers")
    ap.add_argument("--no-tables", action="store_true", help="skip table detection (faster)")
    args = ap.parse_args()

    files = collect(args.inputs)
    if not files:
        sys.exit("No input files.")
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    img_dir = None
    if args.images:
        img_dir = out / "exhibits"; img_dir.mkdir(exist_ok=True)

    results: list[DocResult] = []
    for i, f in enumerate(files, 1):
        doc_id = f"D{i}"
        try:
            r = parse_pdf(f, doc_id, args, img_dir) if f.suffix.lower() in PDF_EXT else parse_other(f, doc_id)
        except Exception as e:
            r = DocResult(doc_id, f, warnings=[f"failed to parse: {e}"])
        results.append(r)

    # ---- manifest
    man = ["# Source Pack", "",
           "Citation anchors: `[D# p# ¶#]` = document, page, paragraph; `[D# p# T#]` = table; "
           "exhibits are tagged `[D# p# Exhibit N]`.", "",
           "| ID | File | Pages kept / total | Exhibits |", "|---|---|---|---|"]
    for r in results:
        man.append(f"| {r.doc_id} | {r.path.name} | {r.pages_kept} / {r.pages_total} | {len(r.exhibits)} |")

    ex_lines = ["# Exhibit Index", "", "| Anchor | Title | Source note | Image |", "|---|---|---|---|"]
    for r in results:
        for e in r.exhibits:
            ex_lines.append(f"| [{e.doc_id} p{e.page} {e.kind} {e.number}] | {e.title.replace('|', '/')} | "
                            f"{e.source_note.replace('|', '/')} | {e.image} |")

    body = []
    for r in results:
        body += ["", "---", f"## {r.doc_id}: {r.path.name}", ""] + r.body

    combined = "\n".join(man + [""] + ex_lines + body) + "\n"
    (out / "combined.md").write_text(combined, encoding="utf-8")
    (out / "exhibits.md").write_text("\n".join(ex_lines) + "\n", encoding="utf-8")

    # ---- console report
    print(f"Wrote {out/'combined.md'}  (~{len(combined)//4:,} tokens)")
    for r in results:
        print(f"  {r.doc_id} {r.path.name}: {r.pages_kept}/{r.pages_total} pages, {len(r.exhibits)} exhibits")
        for w in r.warnings:
            print(f"     ! {w}")


if __name__ == "__main__":
    main()
