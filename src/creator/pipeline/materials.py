"""Human-side helpers for attaching reference materials to a job."""

from __future__ import annotations

from pathlib import Path

from creator.pipeline.job import load_job
from creator.pipeline.workspace import Workspace


def add_material(
    home: Path,
    job_id: str,
    *,
    title: str,
    body: str,
    url: str = "",
    kind: str = "paste",
) -> dict:
    _job, workspace = load_job(home, job_id)
    record = workspace.save_source(title=title, body=body, kind=kind, url=url, by="user")
    workspace.append_event(
        "material.added",
        {"id": record["id"], "title": record["title"], "chars": record["chars"]},
    )
    return record


def add_material_file(home: Path, job_id: str, path: Path, *, title: str | None = None) -> dict:
    text = path.expanduser().read_text(encoding="utf-8")
    return add_material(
        home,
        job_id,
        title=title or path.name,
        body=text,
        kind="file",
    )


def materials_summary(workspace: Workspace) -> list[dict]:
    return workspace.sources()
