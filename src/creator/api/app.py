"""FastAPI app: create/run/list jobs; materials; serves the minimal web UI."""

from __future__ import annotations

import asyncio
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from creator.core.settings import Settings, load_settings
from creator.pipeline.job import create_job, load_job, run_job
from creator.pipeline.materials import add_material
from creator.pipeline.store import job_events, list_jobs
from creator.providers.openai_compat import OpenAICompat

WEB = Path(__file__).resolve().parents[1] / "web"


class BriefBody(BaseModel):
    brief: str = Field(min_length=4, max_length=4000)
    style: str = "default"
    minutes: float | None = Field(default=None, gt=0, le=180)
    model: str | None = None
    run: bool = True


class MaterialBody(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=20, max_length=100_000)
    url: str = Field(default="", max_length=2000)
    kind: str = "paste"


def create_app(
    settings: Settings | None = None,
    *,
    provider=None,
    token: str | None = None,
) -> tuple[FastAPI, str]:
    settings = settings or load_settings()
    settings.home.mkdir(parents=True, exist_ok=True)
    provider = provider or OpenAICompat(settings)
    token = token or secrets.token_urlsafe(18)
    running: dict[str, asyncio.Task] = {}

    def token_ok(value: str | None) -> bool:
        return bool(value) and value.isascii() and secrets.compare_digest(value, token)

    def key_configured() -> bool:
        if hasattr(provider, "settings"):
            return bool(getattr(provider.settings, "api_key", ""))
        return bool(settings.api_key)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        for task in list(running.values()):
            task.cancel()

    app = FastAPI(title="Creator", lifespan=lifespan)
    app.state.settings = settings
    app.state.provider = provider
    app.state.token = token
    app.state.running = running

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        if path == "/healthz":
            return await call_next(request)
        if path == "/" and token_ok(request.query_params.get("t")):
            response = await call_next(request)
            response.set_cookie("creator_console", token, httponly=True, samesite="strict")
            return response
        if token_ok(request.cookies.get("creator_console")):
            return await call_next(request)
        if token_ok(request.headers.get("x-creator-token")):
            return await call_next(request)
        if token_ok(request.query_params.get("t")):
            return await call_next(request)
        if path.startswith("/api/"):
            return JSONResponse({"detail": "unauthorized"}, status_code=401)
        if path == "/":
            return await call_next(request)
        return JSONResponse({"detail": "unauthorized"}, status_code=401)

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    @app.get("/api/session")
    def session():
        response = JSONResponse(
            {
                "ok": True,
                "home": str(settings.home),
                "model": settings.model,
                "key_configured": key_configured(),
            }
        )
        response.set_cookie("creator_console", token, httponly=True, samesite="strict")
        return response

    @app.get("/api/status")
    def status():
        info = (
            provider.status()
            if hasattr(provider, "status")
            else {"provider": type(provider).__name__}
        )
        return {
            "home": str(settings.home),
            "model": settings.model,
            "job_minutes": settings.job_minutes,
            "provider": info,
            "running": [job_id for job_id, task in running.items() if not task.done()],
        }

    @app.get("/api/jobs")
    def jobs(limit: int = Query(40, ge=1, le=200)):
        return {"jobs": list_jobs(settings.home, limit=limit)}

    @app.post("/api/jobs")
    async def new_job(body: BriefBody):
        try:
            job = create_job(settings.home, body.brief, style=body.style)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        if body.run:
            _start(job["id"], minutes=body.minutes, model=body.model)
            job, _ = load_job(settings.home, job["id"])
        return job

    @app.get("/api/jobs/{job_id}")
    def job_detail(job_id: str, after: int = Query(0, ge=0)):
        try:
            job, workspace = load_job(settings.home, job_id)
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        article = None
        path = workspace.root / "package" / "article.md"
        if path.is_file():
            article = path.read_text(encoding="utf-8")
        return {
            "job": job,
            "events": job_events(settings.home, job_id, after=after),
            "article": article,
            "materials": workspace.sources(),
            "running": job_id in running and not running[job_id].done(),
        }

    @app.post("/api/jobs/{job_id}/materials")
    def post_material(job_id: str, body: MaterialBody):
        try:
            load_job(settings.home, job_id)
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        if job_id in running and not running[job_id].done():
            raise HTTPException(409, "writing in progress")
        try:
            record = add_material(
                settings.home,
                job_id,
                title=body.title,
                body=body.body,
                url=body.url,
                kind=body.kind,
            )
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return record

    @app.post("/api/jobs/{job_id}/run")
    async def run(job_id: str, minutes: float | None = None, model: str | None = None):
        try:
            load_job(settings.home, job_id)
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        if job_id in running and not running[job_id].done():
            raise HTTPException(409, "already running")
        _start(job_id, minutes=minutes, model=model)
        job, _ = load_job(settings.home, job_id)
        return job

    @app.get("/", response_class=HTMLResponse)
    def index():
        return HTMLResponse((WEB / "index.html").read_text(encoding="utf-8"))

    def _start(job_id: str, *, minutes: float | None, model: str | None) -> None:
        async def work():
            try:
                await run_job(settings, provider, job_id, minutes=minutes, model=model)
            finally:
                running.pop(job_id, None)

        running[job_id] = asyncio.create_task(work(), name=f"job-{job_id}")

    return app, token
