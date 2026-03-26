"""
Data cleaning pipeline for financial materials:
MD -> Excel -> YoY calculation -> MD replacement

Used to prepare structured, YoY-enhanced materials
for credit analysis and report generation.
"""
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#python data_cleaning.py cases/BNP_2026/materials/05_financial_analysis/balance_sheet.md

import sys
import subprocess
from pathlib import Path


def run_cmd(cmd: list[str]) -> None:
    print("\n>>", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.stdout:
        print(r.stdout.rstrip())
    if r.stderr:
        # openpyxl/pandas 常有 warning，保留输出便于排查
        print(r.stderr.rstrip())
    if r.returncode != 0:
        raise RuntimeError(f"Command failed ({r.returncode}): {' '.join(cmd)}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python finance_run.py <balance_sheet_md_path> [--debug]")
        sys.exit(1)

    debug = "--debug" in sys.argv

    md_path = Path(sys.argv[1]).resolve()
    if not md_path.exists():
        raise FileNotFoundError(f"MD not found: {md_path}")
    if md_path.suffix.lower() != ".md":
        raise ValueError("Input must be a .md file path")

    # Assume helper scripts sit in project root (same folder as finance_run.py)
    root = Path(__file__).resolve().parent
    py = sys.executable  # uses current venv python

    md2excel = root / "md2excel.py"
    add_yoy = root / "add_yoy.py"
    excel2md = root / "excel2md.py"
    replace_md_tables = root / "replace_md_tables.py"

    for p in [md2excel, add_yoy, excel2md, replace_md_tables]:
        if not p.exists():
            raise FileNotFoundError(f"Required script not found: {p}")

    # Derive paths
    xlsx_path = md_path.with_suffix(".xlsx")
    yoy_xlsx_path = md_path.with_name(md_path.stem + "_yoy.xlsx")
    yoy_md_path = md_path.with_name(md_path.stem + "_yoy.md")

    # 1) md -> xlsx
    run_cmd([py, str(md2excel), str(md_path), str(xlsx_path)])

    # 2) add yoy -> yoy xlsx
    cmd = [py, str(add_yoy), str(xlsx_path), str(yoy_xlsx_path)]
    if debug:
        cmd.append("--debug")
    run_cmd(cmd)

    # 3) yoy xlsx -> yoy md
    run_cmd([py, str(excel2md), str(yoy_xlsx_path), str(yoy_md_path)])

    # 4) replace tables in original md
    # Support both variants:
    # - new: replace_md_tables.py <materials_md>
    # - old: replace_md_tables.py <original_md> <new_tables_md> [output_md]
    help_run = subprocess.run([py, str(replace_md_tables)], capture_output=True, text=True)
    usage = (help_run.stdout + "\n" + help_run.stderr).lower()

    if "usage:" in usage and "<materials_md>" in usage:
        run_cmd([py, str(replace_md_tables), str(md_path)])
    else:
        run_cmd([py, str(replace_md_tables), str(md_path), str(yoy_md_path)])

    print("\nDONE")
    print(f"- Updated MD: {md_path}")
    print(f"- Backup MD : {md_path}.bak")
    print(f"- YoY XLSX  : {yoy_xlsx_path}")
    print(f"- YoY MD    : {yoy_md_path}")


if __name__ == "__main__":
    main()
