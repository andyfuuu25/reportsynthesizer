#!/usr/bin/env python3
"""
check_numbers.py - mechanical first-pass audit of a finished brief.

For every bullet in the brief, it finds the citation anchors ([D1 p4 ¶3],
[D1 p4 T1], [D1 p4 Exhibit 2]) and checks that each number in the bullet
actually appears in the cited passage of combined.md.

  python check_numbers.py brief.md parsed/combined.md

Output: one line per bullet: OK / UNVERIFIED (number not in cited text) /
NO CITATION / BAD ANCHOR (anchor not in source pack). Exit code 1 if any
problems, so it can gate a workflow.

A number tagged "(calc.)" (derived) or "(chart)" (read off a chart image) is
skipped; the LLM audit (data_audit.md) checks those instead.
Skill 4 (external research) bullets cite URLs, not anchors, and are skipped.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ANCHOR_RE = re.compile(r"\[(D\d+)\s+p(\d+)\s+(¶\d+|T\d+|(?:Exhibit|Figure|Fig|Chart|Table|Graph)\s*\d+[A-Za-z]?)\]")
# numbers like 3.85, -15, 1,250, 42bp, 3.6%, $1.2bn, 18x, 2026 (years are kept: dates matter too)
NUM_RE = re.compile(r"(?<![\w.])[-+−]?\$?\d{1,3}(?:,\d{3})*(?:\.\d+)?|(?<![\w.])[-+−]?\$?\d+(?:\.\d+)?")
# a derived or chart-read number is tagged right after it: "36bp (calc.)", "~4.1% (chart)"
CALC_RE = re.compile(r"[~\u2248]?[-+\u2212]?\$?[\d.,]+\s*[a-zA-Z%]*(?:\s+[a-zA-Z]+){0,2}\s*\((?:calc\.?|chart)\)", re.IGNORECASE)


def canon(n: str) -> str:
    n = n.replace("−", "-").replace("$", "").replace(",", "").lstrip("+")
    if "." in n:
        n = n.rstrip("0").rstrip(".")
    return n


def numbers(text: str) -> set[str]:
    return {canon(m) for m in NUM_RE.findall(text)}


def load_pack(path: Path) -> dict[tuple, str]:
    """Map (doc, page, ref) -> text. Tables span multiple lines."""
    pack: dict[tuple, str] = {}
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        m = re.match(r"^\[(D\d+) p(\d+) (¶\d+)\] (.*)", ln)
        if m:
            pack[(m[1], m[2], m[3])] = m[4]
        m = re.match(r"^\[(D\d+) p(\d+) (T\d+)\]\s*$", ln)
        if m:
            j, rows = i + 1, []
            while j < len(lines) and lines[j].startswith("|"):
                rows.append(lines[j]); j += 1
            pack[(m[1], m[2], m[3])] = "\n".join(rows)
        m = re.match(r"^\*\*\[(D\d+) p(\d+) (\w+\.? ?\d+[A-Za-z]?)\]\*\* ?(.*)", ln)
        if m:
            # an exhibit anchor covers its caption plus the rest of that page
            j, chunk = i + 1, [m[4]]
            while j < len(lines) and not lines[j].startswith("### "):
                chunk.append(lines[j]); j += 1
            pack[(m[1], m[2], re.sub(r"\s+", " ", m[3]).replace("Fig.", "Figure"))] = "\n".join(chunk)
        i += 1
    return pack


def page_text(pack, doc, page) -> str:
    return "\n".join(v for (d, p, _), v in pack.items() if d == doc and p == page)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    brief = Path(sys.argv[1]).read_text(encoding="utf-8")
    pack = load_pack(Path(sys.argv[2]))

    # stop before the evidence ledger appendix if present
    brief = re.split(r"^#+\s*Evidence Ledger", brief, flags=re.M | re.I)[0]
    bullets = [b.strip() for b in re.findall(r"^\s*[-*]\s+(.*)$", brief, flags=re.M)]

    problems = checked = 0
    for b in bullets:
        if "http" in b and not ANCHOR_RE.search(b):
            continue  # Skill 4 bullet
        anchors = ANCHOR_RE.findall(b)
        body = ANCHOR_RE.sub("", b)
        body_wo_calc = CALC_RE.sub("", body)
        nums = numbers(body_wo_calc)
        if not nums:
            continue
        checked += 1
        short = (body[:90] + "...") if len(body) > 90 else body
        if not anchors:
            problems += 1
            print(f"NO CITATION   {short}")
            continue
        src, bad = "", []
        for doc, page, ref in anchors:
            ref = re.sub(r"\s+", " ", ref).replace("Fig ", "Figure ")
            key = (doc, page, ref)
            if key in pack:
                src += "\n" + pack[key]
            elif page_text(pack, doc, page):
                src += "\n" + page_text(pack, doc, page)  # lenient: same page
                bad.append(f"{doc} p{page} {ref} (paragraph not found; checked whole page)")
            else:
                bad.append(f"{doc} p{page} {ref}")
        missing = sorted(nums - numbers(src), key=lambda x: (len(x), x))
        if bad and not src.strip():
            problems += 1
            print(f"BAD ANCHOR    {short}\n              -> {', '.join(bad)}")
        elif missing:
            problems += 1
            print(f"UNVERIFIED    {short}\n              -> not in cited text: {', '.join(missing)}")
        else:
            print(f"OK            {short}")
    print(f"\n{checked} numeric bullets checked, {problems} need review.")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
