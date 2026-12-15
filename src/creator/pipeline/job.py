"""Create and run one writing job."""

from __future__ import annotations

import time
from pathlib import Path

from creator.agent.loop import AgentLoop, Nudge, finish_tool
from creator.agent.tools import ToolSet, params
from creator.agent.types import ChatProvider
from creator.core.ids import job_id, now
from creator.core.settings import Settings
from creator.pipeline import package
from creator.pipeline.skills import writer_system
from creator.pipeline.workspace import Workspace
from creator.tools import notes, publish, sources, writing


def create_job(home: Path, brief: str, *, style: str = "default") -> dict:
    brief = brief.strip()
    if len(brief) < 4:
        raise ValueError("brief 太短。")
    jid = job_id()
    root = home / "jobs" / jid
    workspace = Workspace(root)
    job = {
        "id": jid,
        "brief": brief,
        "style": style,
        "status": "queued",
        "created_at": now(),
        "workspace": str(root),
    }
    workspace.write_job(job)
    return job


def load_job(home: Path, jid: str) -> tuple[dict, Workspace]:
    root = home / "jobs" / jid
    if not (root / "job.json").is_file():
        raise LookupError(f"job not found: {jid}")
    workspace = Workspace(root)
    return workspace.read_job(), workspace


async def run_job(
    settings: Settings,
    provider: ChatProvider,
    jid: str,
    *,
    minutes: float | None = None,
    model: str | list[str] | None = None,
) -> dict:
    job, workspace = load_job(settings.home, jid)
    job["status"] = "running"
    job["started_at"] = now()
    workspace.write_job(job)

    def emit(kind: str, data: dict) -> None:
        workspace.append_event(kind, data)

    source_list = workspace.sources()
    source_count = len(source_list)

    tools = ToolSet()
    tools.add(*sources.tools(workspace))
    tools.add(*notes.tools(workspace))
    tools.add(*writing.tools(workspace))
    tools.add(*publish.tools(workspace, job))
    tools.add(
        finish_tool(
            "写作任务结束。summary 写一两句交付说明。",
            params({"summary": {"type": "string"}}),
        )
    )

    budget = float(minutes if minutes is not None else settings.job_minutes)
    deadline = time.monotonic() + budget * 60
    models = model or settings.model
    nudges = [
        Nudge(
            "sources",
            lambda loop: (
                source_count > 0 and "list_sources" not in loop.tool_counts and loop.turns >= 0
            ),
            lambda loop: (
                f"本篇有 {source_count} 条参考材料。先 list_sources，再 read_source 读完再用材料写。"
            ),
        ),
        Nudge(
            "draft",
            lambda loop: loop.elapsed_fraction() >= 0.45 and "save_draft" not in loop.tool_counts,
            lambda loop: "过半了，先 save_draft 落下一版完整正文。",
        ),
        Nudge(
            "submit",
            lambda loop: loop.elapsed_fraction() >= 0.8,
            lambda loop: "时间已过 80%。检查正文后 submit_package，再 finish。",
        ),
    ]
    writer = AgentLoop(
        name="writer",
        provider=provider,
        model=models,
        system=writer_system(
            brief=job["brief"],
            style=job.get("style") or "default",
            source_count=source_count,
        ),
        tools=tools,
        deadline=deadline,
        emit=emit,
        closing_seconds=120,
        wrap_up="时间到了。若已有草稿，说明还差什么；没有草稿就概括已有构思。",
        nudges=nudges,
    )
    material_line = (
        f"\n已附参考材料 {source_count} 条，请先读再写。"
        if source_count
        else "\n当前没有参考材料，可先 list_sources 确认。"
    )
    task = (
        f"请根据 brief 完成一篇可发布的文章，并 submit_package。"
        f"{material_line}\n\nbrief：{job['brief']}"
    )
    result = await writer.run(task)

    packaged = writer.state.get("package")
    if packaged is None and workspace.latest_draft() is not None:
        try:
            packaged = package.build(workspace, job)
            emit("package.forced", {"path": packaged["path"]})
        except package.PackageError as error:
            emit("package.failed", {"problems": error.problems})

    status = "completed" if packaged else ("failed" if result.status == "failed" else "incomplete")
    job.update(
        {
            "status": status,
            "finished_at": now(),
            "agent_status": result.status,
            "turns": result.turns,
            "usage": result.usage,
            "error": result.error,
            "summary": (result.finish_args or {}).get("summary") or result.text[:500],
            "package": packaged,
            "source_count": source_count,
        }
    )
    workspace.write_job(job)
    return job
