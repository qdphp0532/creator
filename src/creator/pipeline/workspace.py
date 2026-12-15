"""Per-article working directory."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from creator.core.ids import new_id, now

SOURCE_ID = re.compile(r"s[0-9a-f]{7}")


@dataclass
class Workspace:
    root: Path

    def __post_init__(self) -> None:
        for name in ("sources", "notes", "drafts", "outlines", "package"):
            (self.root / name).mkdir(parents=True, exist_ok=True)

    def _write_json(self, path: Path, data: dict) -> None:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    # -- sources: pasted or saved reference materials ---------------------------------------
    def save_source(
        self,
        *,
        title: str,
        body: str,
        kind: str = "paste",
        url: str = "",
        by: str = "user",
    ) -> dict:
        title = title.strip()
        body = body.strip()
        if not title:
            raise ValueError("材料需要标题。")
        if len(body) < 20:
            raise ValueError("材料正文太短。")
        source_id = "s" + new_id()[:7]
        record = {
            "id": source_id,
            "kind": kind,
            "url": url.strip(),
            "title": title,
            "text": body,
            "chars": len(body),
            "by": by,
            "saved_at": now(),
        }
        self._write_json(self.root / "sources" / f"{source_id}.json", record)
        return record

    def source(self, source_id: str) -> dict:
        if not SOURCE_ID.fullmatch(source_id):
            raise LookupError(f"来源 {source_id} 不存在。")
        path = self.root / "sources" / f"{source_id}.json"
        if not path.is_file():
            raise LookupError(f"来源 {source_id} 不存在。")
        return json.loads(path.read_text(encoding="utf-8"))

    def sources(self) -> list[dict]:
        items = []
        for path in sorted((self.root / "sources").glob("*.json"), key=lambda p: p.stat().st_mtime):
            data = json.loads(path.read_text(encoding="utf-8"))
            items.append(
                {k: data.get(k) for k in ("id", "kind", "url", "title", "chars", "by", "saved_at")}
            )
        return items

    def add_note(self, note: dict) -> dict:
        note = {"id": "n" + new_id()[:7], "saved_at": now(), **note}
        self._write_json(self.root / "notes" / f"{note['id']}.json", note)
        return note

    def notes(self) -> list[dict]:
        paths = sorted((self.root / "notes").glob("*.json"), key=lambda p: p.stat().st_mtime)
        return [json.loads(p.read_text(encoding="utf-8")) for p in paths]

    def save_outline(self, outline: dict) -> dict:
        number = len(list((self.root / "outlines").glob("v*.json"))) + 1
        record = {"version": number, "saved_at": now(), **outline}
        self._write_json(self.root / "outlines" / f"v{number}.json", record)
        return record

    def latest_outline(self) -> dict | None:
        versions = sorted((self.root / "outlines").glob("v*.json"), key=lambda p: int(p.stem[1:]))
        return json.loads(versions[-1].read_text(encoding="utf-8")) if versions else None

    def save_draft(self, content: str, meta: dict) -> dict:
        number = len(list((self.root / "drafts").glob("v*.md"))) + 1
        path = self.root / "drafts" / f"v{number}.md"
        path.write_text(content, encoding="utf-8")
        record = {"version": number, "chars": len(content), "saved_at": now(), **meta}
        self._write_json(self.root / "drafts" / f"v{number}.json", record)
        return record

    def latest_draft(self) -> tuple[str, dict] | None:
        versions = sorted((self.root / "drafts").glob("v*.md"), key=lambda p: int(p.stem[1:]))
        if not versions:
            return None
        path = versions[-1]
        meta = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        return path.read_text(encoding="utf-8"), meta

    def read_job(self) -> dict:
        return json.loads((self.root / "job.json").read_text(encoding="utf-8"))

    def write_job(self, job: dict) -> dict:
        self._write_json(self.root / "job.json", job)
        return job

    def append_event(self, kind: str, data: dict) -> None:
        path = self.root / "events.jsonl"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"at": now(), "kind": kind, "data": data}, ensure_ascii=False))
            handle.write("\n")
