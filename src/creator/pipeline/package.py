"""Assemble article.md + meta.json (text-first MVP; images optional later)."""

from __future__ import annotations

import re
import shutil

from creator.core.ids import now
from creator.pipeline.workspace import Workspace


class PackageError(ValueError):
    def __init__(self, problems: list):
        super().__init__("发布包未通过检查")
        self.problems = problems


def build(workspace: Workspace, job: dict, *, title: str | None = None) -> dict:
    latest = workspace.latest_draft()
    if latest is None:
        raise PackageError([{"type": "还没有稿件"}])
    body, meta = latest
    problems = []
    if len(body.strip()) < 200:
        problems.append({"type": "正文太短"})
    titles = list(meta.get("titles") or [])
    if title:
        titles = [title, *[t for t in titles if t != title]]
    if not titles:
        heading = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
        if heading:
            titles = [heading.group(1).strip()]
            body = body[: heading.start()] + body[heading.end() :].lstrip("\n")
    if not titles:
        problems.append({"type": "缺少标题"})
    if problems:
        raise PackageError(problems)

    package = workspace.root / "package"
    if package.exists():
        shutil.rmtree(package)
    package.mkdir(parents=True)
    chosen = titles[0]
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    article = f"# {chosen}\n\n{body}\n"
    (package / "article.md").write_text(article, encoding="utf-8")
    manifest = {
        "job_id": job["id"],
        "created_at": now(),
        "title": chosen,
        "title_candidates": titles,
        "summary": meta.get("summary") or "",
        "tags": meta.get("tags") or [],
        "draft_version": meta["version"],
        "brief": job.get("brief", ""),
        "style": job.get("style", "default"),
        "chars": len(body),
    }
    (package / "meta.json").write_text(
        __import__("json").dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {"path": str(package), "title": chosen, "chars": len(body), "meta": manifest}
