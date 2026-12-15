"""creator CLI: doctor / write / show / add-material / serve."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import typer

from creator.core.settings import load_settings
from creator.pipeline.job import create_job, load_job, run_job
from creator.pipeline.materials import add_material, add_material_file
from creator.pipeline.store import list_jobs
from creator.providers.openai_compat import OpenAICompat

app = typer.Typer(help="本地创作者流水线：brief → 主笔 → 发布包", no_args_is_help=True)


def main() -> None:
    app()


@app.command()
def doctor(env_file: Path | None = typer.Option(None, "--env")) -> None:
    """检查配置与数据目录。"""
    settings = load_settings(env_file)
    settings.home.mkdir(parents=True, exist_ok=True)
    provider = OpenAICompat(settings)
    rows = [
        ("CREATOR_HOME", str(settings.home), True),
        ("CREATOR_API_BASE_URL", settings.api_base_url, True),
        ("CREATOR_API_KEY", "已配置" if settings.api_key else "未配置", bool(settings.api_key)),
        ("CREATOR_MODEL", settings.model, True),
        ("job_minutes", str(settings.job_minutes), True),
    ]
    for name, detail, ok in rows:
        mark = "✓" if ok else "✗"
        typer.echo(f"{mark} {name}: {detail}")
    status = provider.status()
    typer.echo(f"provider: {json.dumps(status, ensure_ascii=False)}")


@app.command()
def write(
    brief: str = typer.Option(..., "--brief", "-b", help="创作任务说明"),
    style: str = typer.Option("default", "--style"),
    minutes: float | None = typer.Option(None, "--minutes"),
    model: str | None = typer.Option(None, "--model"),
    material_file: list[Path] = typer.Option(
        [], "--material-file", "-m", help="写前附加的参考材料文件，可多次"
    ),
    env_file: Path | None = typer.Option(None, "--env"),
) -> None:
    """根据 brief 写一篇并产出 package/。"""
    settings = load_settings(env_file)
    settings.home.mkdir(parents=True, exist_ok=True)
    job = create_job(settings.home, brief, style=style)
    typer.echo(f"job {job['id']} created at {job['workspace']}")
    for path in material_file or []:
        record = add_material_file(settings.home, job["id"], path)
        typer.echo(f"material {record['id']}: {record['title']} ({record['chars']} chars)")
    provider = OpenAICompat(settings)
    done = asyncio.run(
        run_job(
            settings,
            provider,
            job["id"],
            minutes=minutes,
            model=model,
        )
    )
    typer.echo(
        json.dumps(
            {
                k: done.get(k)
                for k in ("id", "status", "package", "summary", "error", "source_count")
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if done.get("package"):
        typer.echo(f"package: {done['package']['path']}")


@app.command("add-material")
def add_material_cmd(
    job_id: str,
    title: str = typer.Option(..., "--title", "-t"),
    body: str | None = typer.Option(None, "--body", help="直接粘贴正文"),
    file: Path | None = typer.Option(None, "--file", "-f", help="从文件读正文"),
    url: str = typer.Option("", "--url"),
    env_file: Path | None = typer.Option(None, "--env"),
) -> None:
    """给已有任务追加一条参考材料（写之前或写完后都可存，写作中勿加）。"""
    settings = load_settings(env_file)
    if bool(body) == bool(file):
        raise typer.BadParameter("请只提供 --body 或 --file 之一。")
    text = body if body is not None else file.expanduser().read_text(encoding="utf-8")
    record = add_material(settings.home, job_id, title=title, body=text, url=url)
    typer.echo(json.dumps(record, ensure_ascii=False, indent=2))


@app.command()
def show(job_id: str, env_file: Path | None = typer.Option(None, "--env")) -> None:
    """查看任务与发布包正文。"""
    settings = load_settings(env_file)
    job, workspace = load_job(settings.home, job_id)
    typer.echo(json.dumps(job, ensure_ascii=False, indent=2, default=str))
    materials = workspace.sources()
    if materials:
        typer.echo("\n----- materials -----\n")
        typer.echo(json.dumps(materials, ensure_ascii=False, indent=2))
    article = workspace.root / "package" / "article.md"
    if article.is_file():
        typer.echo("\n----- article.md -----\n")
        typer.echo(article.read_text(encoding="utf-8"))


@app.command("list-jobs")
def list_jobs_cmd(env_file: Path | None = typer.Option(None, "--env")) -> None:
    """列出本地任务。"""
    settings = load_settings(env_file)
    typer.echo(json.dumps(list_jobs(settings.home, limit=30), ensure_ascii=False, indent=2))


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host"),
    port: int = typer.Option(7360, "--port"),
    env_file: Path | None = typer.Option(None, "--env"),
) -> None:
    """启动本机 Web + API（与 CLI 共用 pipeline）。"""
    import uvicorn

    from creator.api.app import create_app

    settings = load_settings(env_file)
    settings.home.mkdir(parents=True, exist_ok=True)
    app_instance, token = create_app(settings)
    typer.echo(f"Creator console: http://{host}:{port}/?t={token}")
    typer.echo(f"data: {settings.home}")
    uvicorn.run(app_instance, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
