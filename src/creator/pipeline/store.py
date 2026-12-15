"""List jobs from the local home directory."""

from __future__ import annotations

import json
from pathlib import Path


def list_jobs(home: Path, *, limit: int = 50) -> list[dict]:
    root = home / "jobs"
    if not root.is_dir():
        return []
    items = []
    for path in sorted(root.iterdir(), reverse=True):
        meta = path / "job.json"
        if not meta.is_file():
            continue
        job = json.loads(meta.read_text(encoding="utf-8"))
        items.append(
            {
                "id": job.get("id"),
                "status": job.get("status"),
                "brief": job.get("brief"),
                "style": job.get("style"),
                "created_at": job.get("created_at"),
                "finished_at": job.get("finished_at"),
                "title": (job.get("package") or {}).get("title"),
            }
        )
        if len(items) >= limit:
            break
    return items


def job_events(home: Path, job_id: str, *, after: int = 0) -> list[dict]:
    path = home / "jobs" / job_id / "events.jsonl"
    if not path.is_file():
        return []
    events = []
    for index, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        if index < after or not line.strip():
            continue
        item = json.loads(line)
        item["id"] = index
        events.append(item)
    return events
