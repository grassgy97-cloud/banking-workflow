#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
from pathlib import Path
from typing import Any, List, Optional, Tuple

from openpyxl import load_workbook


def get_table_id_from_a1_comment(ws, fallback: str) -> str:
    """
    Prefer the full TABLE_ID stored in A1.comment by md2excel.py:
      ws["A1"].comment.text == "TABLE_ID: <FULL_ID>"
    """
    try:
        c = ws["A1"].comment
        if c and isinstance(c.text, str):
            t = c.text.strip()
            if t.startswith("TABLE_ID:"):
                return t.split("TABLE_ID:", 1)[1].strip() or fallback
    except Exception:
        pass
    return fallback


def sheet_used_range(ws) -> Tuple[int, int]:
    """
    Determine a practical used range:
    - find last row/col that contains any non-empty value
    - returns (max_row, max_col)
    """
    max_r = 0
    max_c = 0
    for row in ws.iter_rows(values_only=True):
        max_r += 1
        # find last non-empty col in this row
        last_c = 0
        for j, v in enumerate(row, start=1):
            if v is not None and str(v).strip() != "":
                last_c = j
        if last_c > max_c:
            max_c = last_c

    # trim trailing empty rows
    # openpyxl iter_rows walked through ws.max_row by default, so max_r is that.
    # We'll compute last non-empty row by scanning bottom-up.
    last_nonempty_row = 0
    for i in range(ws.max_row, 0, -1):
        row_vals = [ws.cell(i, j).value for j in range(1, ws.max_column + 1)]
        if any(v is not None and str(v).strip() != "" for v in row_vals):
            last_nonempty_row = i
            break

    if last_nonempty_row == 0 or max_c == 0:
        return 0, 0

    return last_nonempty_row, max_c

'''
def normalize_cell(v: Any, header: str = "") -> str:
    if v is None:
        return ""

    # YoY 列：格式化为百分比
    if isinstance(v, (int, float)) and "YoY" in header:
        return f"{v * 100:.2f}%"

    # 普通数值
    if isinstance(v, float):
        return repr(v)

    return str(v)
'''

def normalize_cell(v: Any, header: str = "") -> str:
    if v is None:
        return ""

    # YoY 列：格式化为百分比
    if isinstance(v, (int, float)) and "YoY" in header:
        s = f"{v * 100:.2f}%"
    elif isinstance(v, float):
        s = repr(v)
    else:
        s = str(v)

    # 关键：防止破坏 markdown pipe table
    s = s.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    s = s.replace("|", r"\|")  # escape pipe
    return s

def df_to_md_table(rows: List[List[str]]) -> str:
    """
    Build a markdown pipe table. Assumes rows[0] is header.
    """
    if not rows:
        return ""

    header = rows[0]
    ncol = len(header)

    def pad(r: List[str]) -> List[str]:
        if len(r) < ncol:
            return r + [""] * (ncol - len(r))
        return r[:ncol]

    header = pad(header)
    body = [pad(r) for r in rows[1:]]

    lines = []
    lines.append("| " + " | ".join(header) + " |")
    lines.append("|" + "|".join(["---"] * ncol) + "|")
    for r in body:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def sheet_to_rows(ws) -> List[List[str]]:
    """
    Read sheet into rows of strings, using used range.
    """
    max_r, max_c = sheet_used_range(ws)
    if max_r == 0 or max_c == 0:
        return []

    rows: List[List[str]] = []
    for i in range(1, max_r + 1):
        row = []
        for j in range(1, max_c + 1):
            v = ws.cell(i, j).value
            header = rows[0][j - 1] if rows and j - 1 < len(rows[0]) else ""
            row.append(normalize_cell(v, header))
        rows.append(row)

    # drop fully empty rows at the end (safety)
    while rows and all((c.strip() == "" for c in rows[-1])):
        rows.pop()

    # ensure we have at least header + one row
    if len(rows) < 2:
        return []

    # drop fully empty columns (based on all rows)
    # but keep at least 1 column
    keep_cols = []
    for j in range(len(rows[0])):
        if any((rows[i][j].strip() != "" for i in range(len(rows)))):
            keep_cols.append(j)
    if not keep_cols:
        return []

    rows2 = []
    for r in rows:
        rows2.append([r[j] for j in keep_cols])

    return rows2


def main():
    if len(sys.argv) < 2:
        print("Usage: python excel2md.py <input_xlsx> [output_md]")
        sys.exit(1)

    in_xlsx = Path(sys.argv[1]).resolve()
    if not in_xlsx.exists():
        raise FileNotFoundError(f"Input xlsx not found: {in_xlsx}")

    out_md = Path(sys.argv[2]).resolve() if len(sys.argv) >= 3 else in_xlsx.with_suffix(".md")

    # IMPORTANT: do NOT use data_only=True here if YoY is written as values.
    # If upstream still writes formulas, you'd see blanks; but you've fixed add_yoy.py to write values.
    wb = load_workbook(in_xlsx, data_only=True)

    blocks: List[str] = []
    exported = 0

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]

        rows = sheet_to_rows(ws)
        if not rows:
            continue

        table_id = get_table_id_from_a1_comment(ws, fallback=sheet_name)

        blocks.append(f"TABLE_ID: {table_id}")
        blocks.append("")
        blocks.append(df_to_md_table(rows))
        blocks.append("")
        exported += 1

    if exported == 0:
        raise RuntimeError("No valid tables exported from xlsx (all sheets empty or invalid range).")

    out_md.write_text("\n".join(blocks).rstrip() + "\n", encoding="utf-8")
    print(f"OK: {out_md}  (tables exported: {exported})")


if __name__ == "__main__":
    main()
