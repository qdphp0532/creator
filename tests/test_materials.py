"""Reference materials: workspace, CLI/API path, writer reads sources first."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path

from fastapi.testclient import TestClient

from creator.api.app import create_app
from creator.core.settings import Settings
from creator.pipeline.job import create_job, run_job
from creator.pipeline.materials import add_material, add_material_file
from tests.fakes import SAMPLE_BODY, SAMPLE_MATERIAL, FakeWriter

TOKEN = "test-token-value-32chars!!"


def test_add_material_and_writer_reads_it(tmp_path: Path):
    settings = Settings(home=tmp_path, api_key="test", model="fake", job_minutes=5)
    job = create_job(settings.home, "父母独居，选一台好用的电饭煲")
    record = add_material(
        settings.home,
        job["id"],
        title="适老化摘录",
        body=SAMPLE_MATERIAL,
    )
    assert record["id"].startswith("s")
    fake = FakeWriter()
    done = asyncio.run(run_job(settings, fake, job["id"], minutes=5))
    assert done["status"] == "completed"
    assert done["source_count"] == 1
    assert fake.listed_sources
    assert fake.read_source_ids == [record["id"]]
    article = tmp_path / "jobs" / job["id"] / "package" / "article.md"
    assert "电饭煲" in article.read_text(encoding="utf-8")


def test_material_file_and_api(tmp_path: Path):
    settings = Settings(home=tmp_path, api_key="test", model="fake", job_minutes=5)
    job = create_job(settings.home, "只建任务先贴材料")
    path = tmp_path / "note.txt"
    path.write_text(SAMPLE_MATERIAL, encoding="utf-8")
    file_record = add_material_file(settings.home, job["id"], path, title="文件材料")
    assert file_record["kind"] == "file"

    app, _token = create_app(settings, provider=FakeWriter(), token=TOKEN)
    with TestClient(app) as client:
        assert client.get(f"/?t={TOKEN}").status_code == 200
        created = client.post(
            "/api/jobs",
            json={"brief": "API 路径带材料再写", "run": False},
        )
        assert created.status_code == 200
        job_id = created.json()["id"]
        added = client.post(
            f"/api/jobs/{job_id}/materials",
            json={"title": "粘贴材料", "body": SAMPLE_MATERIAL},
        )
        assert added.status_code == 200
        detail = client.get(f"/api/jobs/{job_id}").json()
        assert len(detail["materials"]) == 1

        client.post(f"/api/jobs/{job_id}/run")
        body = None
        for _ in range(100):
            detail = client.get(f"/api/jobs/{job_id}")
            body = detail.json()
            if body["job"].get("status") == "completed" and body.get("article"):
                break
            time.sleep(0.05)
        assert body["job"]["status"] == "completed"
        assert SAMPLE_BODY.split("\n", 1)[0] in body["article"]
        assert body["job"].get("source_count") == 1
