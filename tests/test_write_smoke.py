"""End-to-end creation mode with a scripted fake model (no network)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from creator.core.settings import Settings
from creator.pipeline.job import create_job, run_job
from tests.fakes import SAMPLE_BODY, FakeWriter


def test_write_smoke(tmp_path: Path):
    settings = Settings(home=tmp_path, api_key="test", model="fake", job_minutes=5)
    job = create_job(settings.home, "父母独居，选一台好用的电饭煲")
    done = asyncio.run(run_job(settings, FakeWriter(), job["id"], minutes=5))
    assert done["status"] == "completed"
    assert done["package"]["title"]
    assert done.get("source_count") == 0
    article = tmp_path / "jobs" / job["id"] / "package" / "article.md"
    assert article.is_file()
    text = article.read_text(encoding="utf-8")
    assert text.startswith("# ")
    assert "电饭煲" in text
    assert SAMPLE_BODY.split("\n", 1)[0] in text
    meta = json.loads((article.parent / "meta.json").read_text(encoding="utf-8"))
    assert meta["job_id"] == job["id"]
