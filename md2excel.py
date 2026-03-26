#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re
import sys
import hashlib
from pathlib import Path
from typing import List, Tuple, Optional, Any

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter


TABLE_ID_RE = re.compile(r"^TABLE_ID:\s*(\S+)\s*$")


def safe_sheet_name(table_id: str) -> str:
    """
    Excel sheet title max length = 31.
    Keep deterministic short name with md5 hash suffix if needed.
    """
    s = table_id.strip()
    if len(s) <= 31:
        return s
    h = hashlib.md5(s.encode("utf-8")).hexdigest()[:6]
    # 31 = 24 + 1 + 6
    return (s[:24] + "_" + h)


def _strip_md_cell(s: str) -> str:
    return s.strip().replace("\u00a0", " ")  # nbsp


def parse_md_table_block(block_lines: List[str]) -> List[List[str]]:
    """
    Parse a markdown pipe table block into 2D list of strings.
    Assumptions:
      - Each row is a line starting with '|'
      - Separator row like |---|---| may exist and should be skipped
    """
    rows: List[List[str]] = []

    for line in block_lines:
        ln = line.strip()
        if not ln.startswith("|"):
            continue
        # split by pipe, drop the first empty and last empty if line ends with '|'
        parts = [p for p in ln.split("|")]
        if parts and parts[0].strip() == "":
            parts = parts[1:]
        if parts and parts[-1].strip() == "":
            parts = parts[:-1]
        cells = [_strip_md_cell(p) for p in parts]

        # skip separator row
        if all(re.fullmatch(r"[:\- ]+", c) is not None for c in cells) and any("-" in c for c in cells):
            continue

        rows.append(cells)

    # normalize width
    if not rows:
        return []

    width = max(len(r) for r in rows)
    for r in rows:
        if len(r) < width:
            r.extend([""] * (width - len(r)))

    return rows


def parse_table_blocks(md_text: str) -> List[Tuple[str, List[str]]]:
    """
    Return: list of (table_id, table_lines)
    Supports multiple tables under the same TABLE_ID:
      - if multiple blocks, suffix __T1/__T2...
      - if only one block, keep original TABLE_ID
    """
    lines = md_text.splitlines()
    results: List[Tuple[str, List[str]]] = []

    current_id: Optional[str] = None
    local_blocks: List[List[str]] = []  # list of table block lines for current_id
    i = 0

    def flush():
        nonlocal current_id, local_blocks, results
        if not current_id:
            return
        if not local_blocks:
            current_id = None
            return

        if len(local_blocks) == 1:
            results.append((current_id, local_blocks[0]))
        else:
            for idx, blk in enumerate(local_blocks, start=1):
                results.append((f"{current_id}__T{idx}", blk))

        current_id = None
        local_blocks = []

    while i < len(lines):
        line = lines[i]
        m = TABLE_ID_RE.match(line.strip())
        if m:
            flush()
            current_id = m.group(1)
            i += 1
            continue

        if current_id and line.lstrip().startswith("|"):
            blk: List[str] = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                blk.append(lines[i].strip())
                i += 1
            # keep meaningful blocks only
            if len(blk) >= 2:
                local_blocks.append(blk)
            continue

        i += 1

    flush()
    return results


def _to_number_if_possible(v: Any) -> Any:
    """
    Convert typical financial-table strings to numbers:
    - remove footnote markers (*, †, ‡) and spaces
    - support parentheses negatives: (123) -> -123
    - remove thousands separators: 1,234 -> 1234
    - keep percent as float: 8.2% -> 0.082
    - if cannot parse, return original string
    """
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return v

    s = str(v).strip()
    if s == "" or s.lower() == "nan":
        return None

    # remove common footnote markers
    s = s.replace("*", "").replace("†", "").replace("‡", "")
    s = s.replace("\u00a0", " ").strip()

    # handle em dash / dash as empty
    if s in {"-", "—", "–"}:
        return None

    # percent
    is_pct = False
    if s.endswith("%"):
        is_pct = True
        s = s[:-1].strip()

    # parentheses negatives
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1].strip()

    # remove commas and spaces inside numbers
    s_num = s.replace(",", "").replace(" ", "")

    # allow leading plus/minus
    try:
        if re.fullmatch(r"[+-]?\d+(\.\d+)?", s_num):
            x = float(s_num)
            if neg:
                x = -x
            if is_pct:
                x = x / 100.0
            # if integer-like, keep int
            if not is_pct and abs(x - int(x)) < 1e-12:
                return int(x)
            return x
    except Exception:
        pass

    # fallback: original (cleaned a bit)
    # restore percent sign if it was percent and not parsed
    if is_pct:
        return s + "%"
    return s


def write_table_to_sheet(wb: Workbook, table_id: str, table_rows: List[List[str]]) -> None:
    """
    Write parsed table rows into a new sheet.
    - Row 1 = header
    - Data from row 2...
    - Store full TABLE_ID in comment of A1 (does not break header layout)
    """
    sheet_name = safe_sheet_name(table_id)
    ws = wb.create_sheet(title=sheet_name)

    # put full table_id into A1 comment (non-intrusive)
    ws["A1"].comment = Comment(f"TABLE_ID: {table_id}", "md2excel")

    # write cells
    for r_idx, row in enumerate(table_rows, start=1):
        for c_idx, cell in enumerate(row, start=1):
            val = cell
            # convert numbers for data rows (keep header row as text)
            if r_idx >= 2:
                val = _to_number_if_possible(cell)
            ws.cell(row=r_idx, column=c_idx, value=val)

    # freeze header
    ws.freeze_panes = "A2"

    # basic column width heuristic
    max_cols = len(table_rows[0]) if table_rows else 1
    for c in range(1, max_cols + 1):
        col_letter = get_column_letter(c)
        # estimate width by header length
        header_val = ws.cell(row=1, column=c).value
        header_len = len(str(header_val)) if header_val is not None else 8
        ws.column_dimensions[col_letter].width = min(max(10, header_len + 2), 45)


def main():
    if len(sys.argv) < 2:
        print("Usage: python md2excel.py <input_md> [output_xlsx]")
        sys.exit(1)

    in_md = Path(sys.argv[1]).resolve()
    if not in_md.exists():
        raise FileNotFoundError(f"Input md not found: {in_md}")

    out_xlsx = Path(sys.argv[2]).resolve() if len(sys.argv) >= 3 else in_md.with_suffix(".xlsx")

    md_text = in_md.read_text(encoding="utf-8", errors="ignore")
    table_blocks = parse_table_blocks(md_text)

    if not table_blocks:
        raise RuntimeError("No TABLE_ID blocks / tables found in the input md.")

    wb = Workbook()
    # remove default sheet
    wb.remove(wb.active)

    exported = 0
    for table_id, block_lines in table_blocks:
        rows = parse_md_table_block(block_lines)
        if not rows or len(rows) < 2:
            continue
        write_table_to_sheet(wb, table_id, rows)
        exported += 1

    if exported == 0:
        raise RuntimeError("Parsed TABLE_ID blocks but no valid tables exported (check table formatting).")

    wb.save(out_xlsx)
    print(f"OK: {out_xlsx}  (tables exported: {exported})")


if __name__ == "__main__":
    main()
