# finance_run.py
# Rough version: read financial tables (xlsx/csv/md tables) + template, then call Gemini to draft finance analysis.
# Later you can refine templates/sentence patterns.

# python finance_run.py cases/BNP_2026 05_financial_analysis/balance_sheet

import os
import sys
import time
import random
from pathlib import Path
from datetime import datetime

import yaml
from dotenv import load_dotenv

from google import genai
from google.genai.errors import ServerError

import pandas as pd
import re


BASE_DIR = Path(__file__).parent
IMG_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


# ------------------------
# IO helpers
# ------------------------

def resolve_material_path(case_dir: Path, section_id: str) -> Path:
    # 先找：cases/<case>/materials/<section_id>.md
    file_md = case_dir / "materials" / f"{section_id}.md"
    file_txt = case_dir / "materials" / f"{section_id}.txt"
    if file_md.exists():
        return file_md
    if file_txt.exists():
        return file_txt

    # 再找：cases/<case>/materials/<section_id>/
    return case_dir / "materials" / section_id


def resolve_material_paths_by_prefix(case_dir: Path, prefix: str) -> list[Path]:
    """
    在 cases/<case>/materials/ 下，读取所有以 prefix 开头的 .md/.txt 单文件（不包含目录），按文件名排序。
    e.g. prefix=balance_sheet -> balance_sheet.md, balance_sheet_2.md, balance_sheet_xxx.md ...
    """
    mat_dir = case_dir / "materials"
    if not mat_dir.exists():
        return []

    files: list[Path] = []
    for ext in (".md", ".txt"):
        files.extend(mat_dir.glob(f"{prefix}*{ext}"))

    files = [p for p in files if p.is_file()]
    return sorted(files, key=lambda p: p.name)


def read_financial_materials_multi(paths: list[Path]) -> str:
    """
    读取多个单文件 materials，并拼接为一个 materials_text。
    """
    blocks: list[str] = []
    for p in paths:
        txt = read_text(p)
        if not (txt or "").strip():
            continue
        blocks.append(f"### SOURCE: {p.name}\n{txt}\n")

    combined = "\n".join(blocks).strip()
    combined = normalize_money_units_to_yi(combined)

    issues = audit_numeric_sanity(combined)
    if issues:
        combined += "\n\n### AUDIT_WARNINGS\n" + "\n".join([f"- {x}" for x in issues]) + "\n"
    return combined


def read_financial_materials_any(path: Path) -> str:
    """
    与 run.py 一致：
    - 如果是单文件：直接读入
    - 如果是目录：递归读表/文本
    """
    if path.is_file():
        return f"### SOURCE: {path.name}\n{read_text(path)}"
    return read_financial_materials(path)


def _to_float_safe(x: str) -> float | None:
    try:
        return float(x)
    except Exception:
        return None


def normalize_money_units_to_yi(text: str) -> str:
    """
    将常见“百万/十亿/million/billion”的金额表达转换为“亿”口径（等值转换）。
    只做明确可识别的单位换算：百万 -> 亿（/100），十亿 -> 亿（*10）
    不处理含糊场景，不做加总/占比/同比推算。
    """
    if not text:
        return text

    # 统一符号
    t = text.replace(",", "")  # 去千分位，便于正则
    # 1) 英文单位（粗糙但够用）
    patterns = [
        (re.compile(r"(\d+(?:\.\d+)?)\s*(?:EUR|€)\s*(?:m|mn|million)\b", re.IGNORECASE),
         lambda m: f"{float(m.group(1))/100:.4g}亿欧元"),
        (re.compile(r"(\d+(?:\.\d+)?)\s*(?:EUR|€)\s*(?:bn|billion)\b", re.IGNORECASE),
         lambda m: f"{float(m.group(1))*10:.4g}亿欧元"),
        (re.compile(r"(\d+(?:\.\d+)?)\s*(?:USD|\$)\s*(?:m|mn|million)\b", re.IGNORECASE),
         lambda m: f"{float(m.group(1))/100:.4g}亿美元"),
        (re.compile(r"(\d+(?:\.\d+)?)\s*(?:USD|\$)\s*(?:bn|billion)\b", re.IGNORECASE),
         lambda m: f"{float(m.group(1))*10:.4g}亿美元"),
    ]
    for pat, repl in patterns:
        t = pat.sub(repl, t)

    # 2) 中文单位
    t = re.sub(r"(\d+(?:\.\d+)?)\s*百万欧元", lambda m: f"{float(m.group(1))/100:.4g}亿欧元", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*十亿欧元", lambda m: f"{float(m.group(1))*10:.4g}亿欧元", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*百万美元", lambda m: f"{float(m.group(1))/100:.4g}亿美元", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*十亿美元", lambda m: f"{float(m.group(1))*10:.4g}亿美元", t)

    return t


AUDIT_FORBIDDEN_TOKENS = [
    " million", "Million", " million ", " billion", "Billion",
    "EUR m", "EUR bn", "USD m", "USD bn",
    "百万", "十亿", "mn", "bn"
]


def audit_numeric_sanity(text: str) -> list[str]:
    """
    扫描材料文本中是否残留不允许的单位/表达。
    返回问题列表；为空表示通过。
    """
    issues = []
    if not text:
        return issues
    for token in AUDIT_FORBIDDEN_TOKENS:
        if token in text:
            issues.append(f"发现不允许的单位/标记：{token}")
    # 额外：防止模型看到 “材料库为空提示”
    if "材料库为空" in text or "【待补充】" in text:
        issues.append("materials_text包含占位提示（可能触发输出【待补充】）")
    return issues


def read_text(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="ignore")


def load_yaml(p: Path) -> dict:
    if not p.exists():
        return {}
    return yaml.safe_load(read_text(p)) or {}


def safe_out_name(section_id: str) -> str:
    return section_id.replace("/", "__").replace("\\", "__")


# ------------------------
# Table reading (rough)
# ------------------------
def _read_csv(p: Path) -> pd.DataFrame:
    # Try common encodings
    for enc in ("utf-8-sig", "utf-8", "gbk", "latin1"):
        try:
            return pd.read_csv(p, encoding=enc)
        except Exception:
            continue
    # last resort
    return pd.read_csv(p, encoding="utf-8", errors="ignore")


def _read_excel(p: Path, sheet: str | None = None) -> pd.DataFrame:
    # If sheet is None: first sheet
    return pd.read_excel(p, sheet_name=sheet or 0)


def _md_table_to_df(md: str) -> pd.DataFrame | None:
    """
    Very rough markdown table parser:
    expects a pipe table like:
    | A | B |
    |---|---|
    | 1 | 2 |
    """
    lines = [ln.strip() for ln in md.splitlines() if ln.strip()]
    pipe_lines = [ln for ln in lines if ln.startswith("|") and "|" in ln[1:]]
    if len(pipe_lines) < 3:
        return None

    header = pipe_lines[0].strip("|")
    sep = pipe_lines[1]
    if "---" not in sep:
        return None
    rows = pipe_lines[2:]

    cols = [c.strip() for c in header.split("|")]
    data = []
    for r in rows:
        parts = [c.strip() for c in r.strip("|").split("|")]
        if len(parts) < len(cols):
            parts += [""] * (len(cols) - len(parts))
        data.append(parts[: len(cols)])
    return pd.DataFrame(data, columns=cols)


def df_to_compact_text(df: pd.DataFrame, title: str, max_rows: int = 40, max_cols: int = 20) -> str:
    """
    Convert dataframe to a compact, model-friendly text block.
    Keeps row/col names and truncates if huge.
    """
    if df is None or df.empty:
        return f"### TABLE: {title}\n(Empty table)\n"

    df2 = df.copy()
    if df2.shape[1] > max_cols:
        df2 = df2.iloc[:, :max_cols]
    if df2.shape[0] > max_rows:
        df2 = df2.iloc[:max_rows, :]

    keep_index = not (df2.index.equals(pd.RangeIndex(start=0, stop=len(df2), step=1)))
    text = df2.to_string(index=keep_index)
    text = normalize_money_units_to_yi(text)

    return f"### TABLE: {title}\n{text}\n"


def read_financial_materials(material_dir: Path) -> str:
    """
    Read all finance-related files under a folder:
    - .xlsx/.xls
    - .csv
    - .md/.txt (including md tables)
    Return combined text for prompt materials.
    """
    if not material_dir.exists():
        return ""

    blocks: list[str] = []
    for p in sorted(material_dir.rglob("*")):
        if not p.is_file():
            continue
        suf = p.suffix.lower()

        try:
            if suf in {".md", ".txt"}:
                txt = read_text(p)
                df = _md_table_to_df(txt)
                if df is not None:
                    blocks.append(df_to_compact_text(df, title=str(p.name)))
                else:
                    blocks.append(f"### SOURCE: {p.name}\n{txt}\n")

            elif suf == ".csv":
                df = _read_csv(p)
                blocks.append(df_to_compact_text(df, title=str(p.name)))

            elif suf in {".xlsx", ".xls"}:
                df = _read_excel(p, sheet=None)
                blocks.append(df_to_compact_text(df, title=str(p.name)))

        except Exception as e:
            blocks.append(f"### SOURCE: {p.name}\n(FAILED TO READ: {e})\n")

    combined = "\n".join(blocks).strip()
    combined = normalize_money_units_to_yi(combined)

    issues = audit_numeric_sanity(combined)
    if issues:
        combined += "\n\n### AUDIT_WARNINGS\n" + "\n".join([f"- {x}" for x in issues]) + "\n"
    return combined


# ------------------------
# Template + prompt
# ------------------------
def resolve_template_path(section_id: str, scope: str) -> Path:
    return BASE_DIR / "templates" / f"{section_id}.md"


def get_section_rules(prompts_cfg: dict, section_id: str) -> dict:
    return prompts_cfg.get(section_id, {}) or {}


def get_target_chars(case_cfg: dict, section_id: str) -> int:
    tc = case_cfg.get("target_chars", {})
    if isinstance(tc, int):
        return int(tc)
    if isinstance(tc, dict):
        if section_id in tc:
            return int(tc[section_id])
        return int(tc.get("default", 260))
    return 260


def build_finance_prompt(
    section_id: str,
    template_text: str,
    materials_text: str,
    rules: list[str],
    target_chars: int,
    bank: str | None = None,
) -> str:
    bank_line = f"【客户/机构】{bank}\n" if bank else ""
    rules_block = "\n".join([f"- {r}" for r in rules]) if rules else "- 正式、克制，不编造"
    materials_block = materials_text if materials_text else "（材料库为空：请输出【待补充】并列出需要补充的信息要点。）"

    return f"""你是银行授信报告写作助手。请严格依据材料库写作，不得编造，不得引入材料库之外的事实或数值。

{bank_line}【板块ID】{section_id}

【模板】
{template_text}

【材料库】
{materials_block}

【硬性要求】
- 输出为自然段（如模板要求多段则按模板），整体篇幅约{target_chars}字
- 本板块必须“读表写作”：结论必须能对应材料库表格信息（例如：收入/利润/ROE/成本收入比/资产质量等）
- 不要求逐行逐列复述表格，但需抓住关键指标及变化方向（同比/环比/阶段性改善或承压）
- 避免口语与套话
- 最终输出中，金额单位必须为“亿+币种”，不得出现百万/十亿/million/billion等单位
- 如材料中存在百万/十亿等口径，允许仅做等值单位转换（百万->亿；十亿->亿），不得进行任何推算


【本板块额外规则】
{rules_block}
"""


# ------------------------
# Gemini call
# ------------------------
def call_gemini(prompt: str, model: str, api_key: str) -> str:
    client = genai.Client(api_key=api_key)

    last_err = None
    for attempt in range(8):
        try:
            resp = client.models.generate_content(model=model, contents=prompt)
            return (resp.text or "").strip()
        except ServerError as e:
            last_err = e
            sleep_s = min(2 ** attempt, 30) + random.uniform(0.5, 1.5)
            time.sleep(sleep_s)
    raise last_err


# ------------------------
# Render finance section
# ------------------------
def render_finance_section(case_dir: Path, case_cfg: dict, prompts_cfg: dict, section_id: str) -> Path:
    scope = (case_cfg.get("scope") or "group").lower()
    bank = case_cfg.get("bank")

    tpl_path = resolve_template_path(section_id, scope)
    if not tpl_path.exists():
        raise FileNotFoundError(f"Template not found: {tpl_path}")

    template_text = read_text(tpl_path)

    # NEW: if materials/<section_id>*.md/.txt exist, read all by prefix (single-file batch mode)
    prefix_files = resolve_material_paths_by_prefix(case_dir, section_id)
    if prefix_files:
        materials_text = read_financial_materials_multi(prefix_files)
    else:
        # fallback: materials/<section_id>.md or materials/<section_id>/ folder
        material_path = resolve_material_path(case_dir, section_id)
        materials_text = read_financial_materials_any(material_path)

    section_prompt_cfg = get_section_rules(prompts_cfg, section_id)
    rules = section_prompt_cfg.get("rules", []) or []
    target_chars = get_target_chars(case_cfg, section_id)

    prompt = build_finance_prompt(
        section_id=section_id,
        template_text=template_text,
        materials_text=materials_text,
        rules=rules,
        target_chars=target_chars,
        bank=bank,
    )

    load_dotenv(BASE_DIR / ".env")
    api_key = os.environ["GEMINI_API_KEY"]
    model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

    text = call_gemini(prompt, model=model, api_key=api_key)

    out_dir = case_dir / "output"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / f"{safe_out_name(section_id)}.md"
    out_path.write_text(text, encoding="utf-8")
    return out_path


def main():
    if len(sys.argv) < 3:
        print(
            "Usage:\n"
            "  python finance_run.py <case_dir> <section_id>\n\n"
            "Example:\n"
            "  python finance_run.py cases/BNP_2026 08_financials/summary\n"
        )
        sys.exit(1)

    case_dir = Path(sys.argv[1]).resolve()
    section_id = sys.argv[2]

    if not case_dir.exists():
        raise FileNotFoundError(f"Case dir not found: {case_dir}")

    case_cfg = load_yaml(case_dir / "config.yaml")
    prompts_cfg = load_yaml(BASE_DIR / "prompts.yaml")

    out_path = render_finance_section(case_dir, case_cfg, prompts_cfg, section_id)
    print("Generated:", out_path)


if __name__ == "__main__":
    main()
