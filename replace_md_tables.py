#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import re
from pathlib import Path

TABLE_ID_RE = re.compile(r"^TABLE_ID:\s*(\S+)\s*$")


def parse_tables(md_text: str) -> dict:
    """
    更鲁棒解析：
    - 找到 TABLE_ID 行
    - 在其后最多向下扫描 200 行，找到第一段连续以 '|' 开头的表格
    """
    lines = md_text.splitlines()
    tables = {}
    i = 0

    while i < len(lines):
        m = TABLE_ID_RE.match(lines[i].strip())
        if not m:
            i += 1
            continue

        table_id = m.group(1)
        i += 1

        # scan forward to find first table block
        scan_limit = min(i + 200, len(lines))
        j = i
        while j < scan_limit and not lines[j].lstrip().startswith("|"):
            j += 1

        table_lines = []
        while j < len(lines) and lines[j].lstrip().startswith("|"):
            table_lines.append(lines[j].strip())
            j += 1

        if table_lines:
            tables[table_id] = "\n".join(table_lines).strip()

        i = j  # continue after the table (or after scan window)

    return tables



def replace_tables_safe(original_md: str, new_tables: dict) -> tuple[str, list]:
    """
    返回：
    - 新 md 文本
    - 未被替换的 TABLE_ID 列表（用于校验）
    """
    lines = original_md.splitlines()
    out = []
    i = 0
    missed = []

    while i < len(lines):
        m = TABLE_ID_RE.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue

        table_id = m.group(1)
        out.append(lines[i])
        i += 1

        # 跳过旧表
        skipped = False
        while i < len(lines) and lines[i].lstrip().startswith("|"):
            skipped = True
            i += 1

        if table_id in new_tables:
            out.append(new_tables[table_id])
        else:
            missed.append(table_id)
            if skipped:
                out.append("【原表保留：未找到对应 YoY 表】")

    return "\n".join(out), missed


def main():
    if len(sys.argv) != 2:
        print("Usage: python replace_md_tables.py <materials_md>")
        sys.exit(1)

    orig_path = Path(sys.argv[1]).resolve()
    if not orig_path.exists():
        raise FileNotFoundError(orig_path)

    # 自动寻找 *_yoy.md
    yoy_path = orig_path.with_name(orig_path.stem + "_yoy.md")
    if not yoy_path.exists():
        raise FileNotFoundError(f"YoY md not found: {yoy_path}")

    orig_text = orig_path.read_text(encoding="utf-8")
    yoy_text = yoy_path.read_text(encoding="utf-8")

    new_tables = parse_tables(yoy_text)
    merged_text, missed = replace_tables_safe(orig_text, new_tables)

    # 安全校验：至少替换到 1 张表，且没有严重缺失
    if not new_tables:
        raise RuntimeError("No tables found in YoY md, aborting.")
    if missed:
        print("WARNING: Some TABLE_ID not replaced:", ", ".join(missed))

    # 备份原文件
    bak_path = orig_path.with_suffix(orig_path.suffix + ".bak")
    if not bak_path.exists():
        bak_path.write_text(orig_text, encoding="utf-8")

    # 原地写回
    orig_path.write_text(merged_text, encoding="utf-8")
    print(f"OK: updated {orig_path}")
    print(f"Backup: {bak_path}")


if __name__ == "__main__":
    main()
