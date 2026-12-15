"""Assemble stage prompts from portable skills; styles stay in styles/<id>/."""

from __future__ import annotations

import json
from pathlib import Path

from creator.pipeline.skillpack import load_skill

ROOT = Path(__file__).resolve().parents[1]
PKG_STYLES = ROOT / "styles"


def style_voice(style: str = "default") -> str:
    path = PKG_STYLES / style / "voice.md"
    if path.is_file():
        return path.read_text(encoding="utf-8").strip()
    if style == "default":
        return load_skill("article-production").ref("voice-default.md")
    raise FileNotFoundError(f"style {style} missing voice.md")


def style_meta(style: str = "default") -> dict:
    path = PKG_STYLES / style / "style.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    if style == "default":
        return {
            "label": "默认随笔",
            "order": 10,
            "purpose": "把一个具体问题想清楚，写成有判断的短文。",
            "choose_when": "用户给了 brief，需要一篇结构清楚、可直接发布的文章。",
        }
    raise FileNotFoundError(f"style {style} missing style.json")


def list_styles() -> list[dict]:
    rows: list[dict] = []
    if not PKG_STYLES.is_dir():
        return rows
    for folder in sorted(PKG_STYLES.iterdir()):
        meta_path = folder / "style.json"
        if not meta_path.is_file():
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        rows.append({"id": folder.name, **meta})
    rows.sort(key=lambda r: (r.get("order", 100), r["id"]))
    return rows


def workflow_text(*, source_count: int = 0) -> str:
    if source_count > 0:
        return (
            "# 工作方式\n\n"
            f"本篇已有 {source_count} 条参考材料。\n"
            "1. 先 list_sources，再对相关条目 read_source 读全文。\n"
            "2. 用 save_note 记下材料里要用的判断与事实（不编造材料没有的细节）。\n"
            "3. save_outline 写结构（洞见、分段、开头样段）。\n"
            "4. save_draft 保存完整正文（Markdown），并给 titles / summary / tags。\n"
            "5. submit_package，再 finish。\n"
            "长文必须通过工具保存。有材料时，判断要能回到材料；材料不够就缩小断言范围。"
        )
    return (
        "# 工作方式\n\n"
        "1. 先 list_sources 确认有没有参考材料。\n"
        "2. 没有材料时，凭 brief 与公开常识写清依据，不要编造亲身经历。\n"
        "3. save_outline 写结构（洞见、分段、开头样段）。\n"
        "4. 用 save_note 记下关键判断。\n"
        "5. save_draft 保存完整正文（Markdown），并给 titles / summary / tags。\n"
        "6. submit_package，再 finish。\n"
        "长文必须通过工具保存，不要在对话里直接倾倒全文。"
    )


def prompt_ref(skill_id: str, name: str = "prompt.md") -> str:
    return load_skill(skill_id).ref(name)


def writer_system(*, brief: str, style: str = "default", source_count: int = 0) -> str:
    pack = load_skill("article-production")
    meta = style_meta(style)
    parts = [
        "# 身份\n\n你是本地创作者工具里的主笔。用户给了 brief，你负责想清楚、写完、提交发布包。",
        pack.ref("identity.md"),
        pack.ref("conception.md"),
        pack.ref("article-craft.md"),
        f"# 文风：{meta.get('label', style)}\n\n" + style_voice(style),
        workflow_text(source_count=source_count),
        f"# 本篇 brief\n\n{brief.strip()}",
    ]
    return "\n\n".join(parts)
