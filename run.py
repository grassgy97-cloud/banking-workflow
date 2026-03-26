import sys
import os
from pathlib import Path
from datetime import datetime

import yaml
from dotenv import load_dotenv
from google import genai

import time
import random
from google.genai.errors import ServerError
from google.genai import types

BASE_DIR = Path(__file__).parent  # 项目根目录（run.py 所在目录）
IMG_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}

# ------------------------
# 基础IO
# ------------------------
'''run method: python run.py cases/BNP_2026 07_market_data/share_price'''

def read_text(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="ignore")


def read_materials(case_dir: Path, section_id: str) -> tuple[str, list]:
    folder = case_dir / "materials" / section_id
    text_parts = []
    if folder.exists():
        for p in sorted(folder.rglob("*")):
            if p.is_file() and p.suffix.lower() in {".md", ".txt"}:
                text_parts.append(f"\n\n### SOURCE: {p.name}\n{p.read_text(encoding='utf-8', errors='ignore')}")
    text_blob = "\n".join(text_parts).strip()

    '''# 关键：仅对 cds 这种需要读图的 section 附加图片
    img_parts = []
    if section_id.endswith("/cds") or section_id == "07_market_data/cds":
        img_parts = read_image_parts(folder)'''

    # 关键：对需要读图的 section 附加图片
    img_parts = []
    if section_id in {"07_market_data/cds", "07_market_data/share_price"} or section_id.endswith(
            ("/cds", "/share_price")):
        img_parts = read_image_parts(folder)

    return text_blob, img_parts


'''def read_materials(material_dir: Path) -> str:
    if not material_dir.exists():
        return ""

    parts = []
    for p in sorted(material_dir.glob("**/*")):
        if p.is_file() and p.suffix.lower() in {".md", ".txt"}:
            parts.append(f"\n\n### SOURCE: {p.relative_to(material_dir)}\n{read_text(p)}")
    return "\n".join(parts).strip()'''


def safe_out_name(section_id: str) -> str:
    # 07_market_data/cds -> 07_market_data__cds
    return section_id.replace("/", "__").replace("\\", "__")


# ------------------------
# 配置加载
# ------------------------
def load_yaml(p: Path) -> dict:
    if not p.exists():
        return {}
    return yaml.safe_load(read_text(p)) or {}


def get_target_chars(case_cfg: dict, section_id: str) -> int:
    tc = case_cfg.get("target_chars", {})
    if isinstance(tc, int):
        return tc
    if isinstance(tc, dict):
        # 支持：default + 覆盖项（key 可以是精确 section_id）
        if section_id in tc:
            return int(tc[section_id])
        return int(tc.get("default", 220))
    return 220


def get_section_rules(prompts_cfg: dict, section_id: str) -> dict:
    # prompts.yaml 里按 section_id 精确匹配
    return prompts_cfg.get(section_id, {}) or {}


# ------------------------
# 模板选择逻辑（含业务方案单体/集团）
# ------------------------
def resolve_template_path(section_id: str, scope: str) -> Path:
    """
    - 01_business_plan: 根据 scope 选 solo.md / group.md
    - 其他：templates/<section_id>.md
    """
    if section_id == "01_business_plan":
        fname = "group.md" if scope == "group" else "solo.md"
        return BASE_DIR / "templates" / "01_business_plan" / fname

    # 例：07_market_data/cds -> templates/07_market_data/cds.md
    return BASE_DIR / "templates" / f"{section_id}.md"


def resolve_material_dir(case_dir: Path, section_id: str) -> Path:
    # cases/<case>/materials/<section_id>/
    return case_dir / "materials" / section_id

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

def _mime_for(p: Path) -> str:
    ext = p.suffix.lower()
    if ext in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if ext == ".png":
        return "image/png"
    if ext == ".webp":
        return "image/webp"
    return "application/octet-stream"

def read_image_parts(folder: Path) -> list:
    """将 folder 下所有图片转为可喂给 genai 的 Part"""
    parts = []
    if not folder.exists():
        return parts
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.suffix.lower() in IMG_SUFFIXES:
            parts.append(types.Part.from_bytes(data=p.read_bytes(), mime_type=_mime_for(p)))
    return parts


# ------------------------
# Prompt 构建
# ------------------------
def build_prompt(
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

    return f"""你是银行授信报告写作助手。请严格依据材料库写作，不得编造。

{bank_line}【板块ID】{section_id}

【模板】
{template_text}

【材料库】
{materials_block}

【硬性要求】
- 输出为自然段（如模板要求多段则按模板），每个自然段长度约{target_chars}字
- 如材料不足：用【待补充】明确标出缺口，不要臆测
- 避免口语与套话

【本板块额外规则】
{rules_block}
"""


# ------------------------
# 调用 Gemini（API Key 模式）
# ------------------------
'''def call_gemini(prompt: str, model: str, api_key: str) -> str:
    client = genai.Client(api_key=api_key)

    last_err = None
    for attempt in range(8):  # 多给几次
        try:
            resp = client.models.generate_content(
                model=model,
                contents=prompt
            )
            return (resp.text or "").strip()
        except ServerError as e:
            last_err = e
            # 503 专用退避：慢一点，但稳
            sleep_s = min(2 ** attempt, 30) + random.uniform(0.5, 1.5)
            time.sleep(sleep_s)

    raise last_err'''

def call_gemini(contents, model: str, api_key: str) -> str:
    """
    contents 可以是：
    - str（纯文本）
    - list（例如 [prompt_text, <image_part>, <image_part> ...]）
    """
    client = genai.Client(api_key=api_key)

    last_err = None
    for attempt in range(8):
        try:
            resp = client.models.generate_content(
                model=model,
                contents=contents
            )
            return (resp.text or "").strip()
        except ServerError as e:
            last_err = e
            sleep_s = min(2 ** attempt, 30) + random.uniform(0.5, 1.5)
            time.sleep(sleep_s)

    raise last_err

# ------------------------
# 渲染单板块
# ------------------------
def render_section(case_dir: Path, case_cfg: dict, prompts_cfg: dict, section_id: str) -> Path:
    scope = (case_cfg.get("scope") or "group").lower()
    bank = case_cfg.get("bank")

    tpl_path = resolve_template_path(section_id, scope)
    if not tpl_path.exists():
        raise FileNotFoundError(f"Template not found: {tpl_path}")

    template_text = read_text(tpl_path)
    '''material_path = resolve_material_path(case_dir, section_id)
    if material_path.is_file():
        materials_text = f"### SOURCE: {material_path.name}\n{read_text(material_path)}"
    else:
        materials_text = read_materials(material_path)

    section_prompt_cfg = get_section_rules(prompts_cfg, section_id)
    rules = section_prompt_cfg.get("rules", []) or []
    target_chars = get_target_chars(case_cfg, section_id)

    prompt = build_prompt(
        section_id=section_id,
        template_text=template_text,
        materials_text=materials_text,
        rules=rules,
        target_chars=target_chars,
        bank=bank,
    )

    # 读取环境
    load_dotenv(BASE_DIR / ".env")
    api_key = os.environ["GEMINI_API_KEY"]
    model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")  # 默认给个稳的兜底

    text = call_gemini(prompt, model=model, api_key=api_key)'''
    # ---- materials：优先读取同名单文件；否则读取目录（并可能附带图片parts） ----
    material_path = resolve_material_path(case_dir, section_id)

    img_parts = []
    if material_path.is_file():
        materials_text = f"### SOURCE: {material_path.name}\n{read_text(material_path)}"
    else:
        # 目录：返回 (text, img_parts)
        materials_text, img_parts = read_materials(case_dir, section_id)
        if (not materials_text) and img_parts:
            materials_text = "（材料库仅包含股价图表，正文请以随附图片为主要信息来源进行趋势性描述。）"


    section_prompt_cfg = get_section_rules(prompts_cfg, section_id)
    rules = section_prompt_cfg.get("rules", []) or []
    target_chars = get_target_chars(case_cfg, section_id)

    prompt = build_prompt(
        section_id=section_id,
        template_text=template_text,
        materials_text=materials_text,
        rules=rules,
        target_chars=target_chars,
        bank=bank,
    )

    # 读取环境
    load_dotenv(BASE_DIR / ".env")
    api_key = os.environ["GEMINI_API_KEY"]
    model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

    # 关键：如有图，使用多模态 contents；否则仍走纯文本
    contents = [prompt] + img_parts if img_parts else prompt
    text = call_gemini(contents, model=model, api_key=api_key)


    out_dir = case_dir / "output"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / f"{safe_out_name(section_id)}.md"
    out_path.write_text(text, encoding="utf-8")

    return out_path


def assemble_report(case_dir: Path, section_ids: list[str]) -> Path:
    out_dir = case_dir / "output"
    out_dir.mkdir(exist_ok=True)

    blocks = []
    blocks.append(f"# Report Draft\nGenerated: {datetime.now().isoformat(timespec='seconds')}\n")

    for sid in section_ids:
        p = out_dir / f"{safe_out_name(sid)}.md"
        if p.exists():
            blocks.append(f"\n\n## {sid}\n")
            blocks.append(read_text(p))
        else:
            blocks.append(f"\n\n## {sid}\n【未生成】")

    report_path = out_dir / "report_full.md"
    report_path.write_text("\n".join(blocks).strip() + "\n", encoding="utf-8")
    return report_path


# ------------------------
# CLI 入口
# ------------------------
def main():
    if len(sys.argv) < 2:
        print("Usage:\n  python run.py <case_dir> [section_id]\n"
              "Examples:\n  python run.py cases/Santander_2026\n"
              "  python run.py cases/Santander_2026 07_market_data/cds")
        sys.exit(1)

    case_dir = Path(sys.argv[1]).resolve()
    if not case_dir.exists():
        raise FileNotFoundError(f"Case dir not found: {case_dir}")

    case_cfg = load_yaml(case_dir / "config.yaml")
    prompts_cfg = load_yaml(BASE_DIR / "prompts.yaml")

    # 单跑某个 section
    if len(sys.argv) >= 3:
        section_id = sys.argv[2]
        out_path = render_section(case_dir, case_cfg, prompts_cfg, section_id)
        print("Generated:", out_path)
        return

    # 全跑：按 config.yaml 的 run 列表
    run_list = case_cfg.get("run", []) or []
    if not run_list:
        raise ValueError("config.yaml 缺少 run 列表（需要指定要生成的板块ID）")

    generated = []
    for sid in run_list:
        out_path = render_section(case_dir, case_cfg, prompts_cfg, sid)
        generated.append(out_path)
        print("Generated:", out_path)

    # 拼总稿（可选，但默认做）
    report_path = assemble_report(case_dir, run_list)
    print("Assembled:", report_path)


if __name__ == "__main__":
    main()
