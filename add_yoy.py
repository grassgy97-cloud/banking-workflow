#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple, Optional

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

# Match: "<base> (YYYY-MM-DD)"
DATE_COL_RE = re.compile(r"^(?P<base>.+?)\s*\((?P<date>\d{4}-\d{2}-\d{2})\)\s*$")

# Match: "Current (YYYY-MM-DD)" / "Prior (YYYY-MM-DD)" (BS main style)
CUR_RE = re.compile(r"^Current\s*\((\d{4}-\d{2}-\d{2})\)\s*$")
PRI_RE = re.compile(r"^Prior\s*\((\d{4}-\d{2}-\d{2})\)\s*$")


def is_numeric_like(v) -> bool:
    # openpyxl may return int/float for numbers, None for blanks, str for text
    return isinstance(v, (int, float)) and v is not None


def get_headers(ws) -> List[Optional[str]]:
    return [c.value for c in ws[1]]


def dated_groups(headers: List[Optional[str]]) -> Dict[str, List[int]]:
    """
    Return: date -> list of column indices (1-based) that end with (date)
    """
    out: Dict[str, List[int]] = {}
    for idx, h in enumerate(headers, start=1):
        if not isinstance(h, str):
            continue
        m = DATE_COL_RE.match(h.strip())
        if not m:
            continue
        date = m.group("date")
        out.setdefault(date, []).append(idx)
    return out


def find_bs_current_prior(headers: List[Optional[str]]) -> Tuple[Optional[int], Optional[int], Optional[str], Optional[str]]:
    """
    Return (cur_col_idx, pri_col_idx, cur_date, pri_date) if Current/Prior columns exist.
    """
    cur_idx = None
    pri_idx = None
    cur_date = None
    pri_date = None
    for i, h in enumerate(headers, start=1):
        if not isinstance(h, str):
            continue
        mc = CUR_RE.match(h.strip())
        mp = PRI_RE.match(h.strip())
        if mc:
            cur_idx = i
            cur_date = mc.group(1)
        if mp:
            pri_idx = i
            pri_date = mp.group(1)
    return cur_idx, pri_idx, cur_date, pri_date


def _calc_yoy_ratio(v_cur, v_pri) -> Optional[float]:
    """
    YoY ratio = cur/prior - 1
    Return None if not computable.
    """
    if not is_numeric_like(v_cur) or not is_numeric_like(v_pri):
        return None
    if v_pri == 0:
        return None
    try:
        return (v_cur / v_pri) - 1.0
    except Exception:
        return None


def _calc_yoy_delta_over_prior(v_cur, v_pri) -> Optional[float]:
    """
    YoY ratio = (cur-prior)/prior
    Return None if not computable.
    """
    if not is_numeric_like(v_cur) or not is_numeric_like(v_pri):
        return None
    if v_pri == 0:
        return None
    try:
        return ((v_cur - v_pri) / v_pri)
    except Exception:
        return None


def add_yoy_lastcol(ws, debug: bool = False) -> int:
    """
    Notes mode:
    - group columns by date
    - pick the rightmost column of each date as "total"
    - if there are exactly 2 dates, add one YoY column: current_total/prior_total - 1
    Writes VALUES (not formulas) to avoid openpyxl data_only issues.
    """
    headers = get_headers(ws)
    groups = dated_groups(headers)
    dates = sorted(groups.keys())
    if len(dates) != 2:
        return 0

    prior_date, current_date = dates[0], dates[1]
    prior_col = max(groups[prior_date])
    current_col = max(groups[current_date])

    prior_header = headers[prior_col - 1]
    current_header = headers[current_col - 1]

    new_col = ws.max_column + 1
    ws.cell(row=1, column=new_col).value = f"YoY (lastcol) ({current_date} vs {prior_date})"

    if debug:
        print(
            f"[{ws.title}] prior={prior_date} col={get_column_letter(prior_col)}({prior_header}) "
            f"current={current_date} col={get_column_letter(current_col)}({current_header}) "
            f"-> YoY col={get_column_letter(new_col)}"
        )

    for r in range(2, ws.max_row + 1):
        v_pri = ws.cell(row=r, column=prior_col).value
        v_cur = ws.cell(row=r, column=current_col).value
        tgt = ws.cell(row=r, column=new_col)

        yoy = _calc_yoy_ratio(v_cur, v_pri)
        if yoy is None:
            tgt.value = None
        else:
            tgt.value = float(yoy)          # VALUE
            tgt.number_format = "0.00%"     # DISPLAY

    return 1


def add_yoy_bs(ws, debug: bool = False) -> int:
    """
    Prefer BS style Current/Prior columns.
    If not found, fallback to lastcol by date logic.
    Writes VALUES (not formulas).
    """
    headers = get_headers(ws)
    cur_idx, pri_idx, cur_date, pri_date = find_bs_current_prior(headers)

    if cur_idx and pri_idx:
        new_col = ws.max_column + 1
        ws.cell(row=1, column=new_col).value = f"YoY ({cur_date} vs {pri_date})"
        if debug:
            print(
                f"[{ws.title}] BS mode Current/Prior: pri={get_column_letter(pri_idx)} "
                f"cur={get_column_letter(cur_idx)} -> {get_column_letter(new_col)}"
            )

        for r in range(2, ws.max_row + 1):
            v_pri = ws.cell(row=r, column=pri_idx).value
            v_cur = ws.cell(row=r, column=cur_idx).value
            tgt = ws.cell(row=r, column=new_col)

            yoy = _calc_yoy_delta_over_prior(v_cur, v_pri)
            if yoy is None:
                tgt.value = None
            else:
                tgt.value = float(yoy)      # VALUE
                tgt.number_format = "0.00%"

        return 1

    # fallback
    return add_yoy_lastcol(ws, debug=debug)


def main():
    if len(sys.argv) < 2:
        print("Usage: python add_yoy.py <input_xlsx> [output_xlsx] [--debug]")
        sys.exit(1)

    in_xlsx = Path(sys.argv[1]).resolve()
    if not in_xlsx.exists():
        raise FileNotFoundError(f"Input not found: {in_xlsx}")

    debug = "--debug" in sys.argv

    out_xlsx = None
    # output arg: second position if present and not a flag
    if len(sys.argv) >= 3 and not sys.argv[2].startswith("--"):
        out_xlsx = Path(sys.argv[2]).resolve()
    if out_xlsx is None:
        out_xlsx = in_xlsx.with_name(in_xlsx.stem + "_yoy.xlsx")

    wb = load_workbook(in_xlsx)

    total_added = 0
    for name in wb.sheetnames:
        ws = wb[name]
        if ws.max_row < 2 or ws.max_column < 2:
            continue

        # BS main: use Current/Prior if present; otherwise fallback logic still works.
        if ws.title == "BS_MAIN_CONSOLIDATED":
            added = add_yoy_bs(ws, debug=debug)
        else:
            # Notes: only lastcol YoY
            added = add_yoy_lastcol(ws, debug=debug)

        total_added += added

    wb.save(out_xlsx)
    print(f"OK: {out_xlsx}  (YoY columns added: {total_added})")


if __name__ == "__main__":
    main()
