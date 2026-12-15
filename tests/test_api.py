"""HTTP API smoke with FakeWriter (no network)."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from creator.api.app import create_app
from creator.core.settings import Settings
from tests.fakes import SAMPLE_BODY, FakeWriter

TOKEN = "test-token-value-32chars!!"


def test_api_create_and_run(tmp_path):
    settings = Settings(home=tmp_path, api_key="test", model="fake", job_minutes=5)
    app, _token = create_app(settings, provider=FakeWriter(), token=TOKEN)
    with TestClient(app) as client:
        assert client.get("/api/status").status_code == 401
        assert client.get(f"/?t={TOKEN}").status_code == 200
        assert client.get("/api/status").status_code == 200

        created = client.post("/api/jobs", json={"brief": "父母独居选电饭煲", "run": True})
        assert created.status_code == 200
        job_id = created.json()["id"]

        body = None
        for _ in range(100):
            detail = client.get(f"/api/jobs/{job_id}")
            body = detail.json()
            if body["job"].get("status") == "completed" and body.get("article"):
                break
            time.sleep(0.05)

        assert body is not None
        assert body["job"]["status"] == "completed"
        assert "电饭煲" in (body["article"] or "")
        assert SAMPLE_BODY.split("\n", 1)[0] in body["article"]
        listed = client.get("/api/jobs").json()["jobs"]
        assert any(j["id"] == job_id for j in listed)
