"""Load portable Agent Skill packs from repo `skills/` or installed `skills_data/`."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_REPO_SKILLS = ROOT.parents[1] / "skills"
_PKG_SKILLS = ROOT / "skills_data"

STAGE_SKILLS = {
    "discover": "topic-discovery",
    "research": "material-research",
    "fit": "fit-check",
    "style": "style-recommend",
    "writing": "article-production",
    "qa": "article-qa",
}

RESERVED_SKILLS = ("radar-scan", "lead-scheduler")


@dataclass(frozen=True)
class SkillPack:
    id: str
    root: Path
    name: str
    description: str
    body: str

    def ref(self, name: str) -> str:
        path = self.root / "references" / name
        if not path.is_file():
            raise FileNotFoundError(f"skill {self.id} missing references/{name}")
        return path.read_text(encoding="utf-8").strip()

    def has_ref(self, name: str) -> bool:
        return (self.root / "references" / name).is_file()


def skills_roots() -> list[Path]:
    roots: list[Path] = []
    if _REPO_SKILLS.is_dir():
        roots.append(_REPO_SKILLS)
    if _PKG_SKILLS.is_dir():
        roots.append(_PKG_SKILLS)
    return roots


def resolve_skill_dir(skill_id: str) -> Path:
    for root in skills_roots():
        path = root / skill_id
        if (path / "SKILL.md").is_file():
            return path
    raise FileNotFoundError(f"portable skill not found: {skill_id}")


def _parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    raw = text[3:end].strip()
    body = text[end + 4 :].lstrip("\n")
    meta: dict[str, str] = {}
    key = None
    chunks: list[str] = []
    for line in raw.splitlines():
        if key and (line.startswith("  ") or line.startswith("\t") or line.startswith(">")):
            chunks.append(line.strip())
            continue
        if key and chunks:
            meta[key] = " ".join(chunks).strip()
            key, chunks = None, []
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        if value in {">-", "|", ">"}:
            chunks = []
            continue
        meta[key] = value.strip("\"'")
        key = None
    if key and chunks:
        meta[key] = " ".join(chunks).strip()
    return meta, body


@lru_cache(maxsize=32)
def load_skill(skill_id: str) -> SkillPack:
    root = resolve_skill_dir(skill_id)
    text = (root / "SKILL.md").read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(text)
    name = meta.get("name") or skill_id
    if name != skill_id:
        raise ValueError(f"skill folder {skill_id} name mismatch: {name}")
    description = meta.get("description") or ""
    return SkillPack(
        id=skill_id,
        root=root,
        name=name,
        description=description,
        body=body.strip(),
    )


def list_skills() -> list[dict]:
    found: dict[str, Path] = {}
    for root in skills_roots():
        for path in sorted(root.iterdir()):
            if path.is_dir() and (path / "SKILL.md").is_file():
                found.setdefault(path.name, path)
    rows = []
    for skill_id in sorted(found):
        pack = load_skill(skill_id)
        rows.append(
            {
                "id": pack.id,
                "description": pack.description,
                "path": str(pack.root),
                "stage": next((s for s, sid in STAGE_SKILLS.items() if sid == skill_id), None),
                "reserved": skill_id in RESERVED_SKILLS,
            }
        )
    return rows


def skill_for_stage(stage: str) -> SkillPack:
    skill_id = STAGE_SKILLS.get(stage)
    if not skill_id:
        raise KeyError(f"no skill mapped for stage: {stage}")
    return load_skill(skill_id)
