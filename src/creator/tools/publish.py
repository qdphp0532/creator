from creator.agent.tools import Tool, ToolError, params
from creator.pipeline import package
from creator.pipeline.workspace import Workspace


def tools(workspace: Workspace, job: dict) -> list[Tool]:
    async def submit_package(ctx, args):
        try:
            result = package.build(workspace, job, title=args.get("title"))
        except package.PackageError as error:
            raise ToolError(
                "发布包未通过检查：" + "；".join(f"{p['type']}" for p in error.problems)
            ) from None
        ctx.state["package"] = result
        return {**result, "next": "发布包已完成。调用 finish 结束任务。"}

    return [
        Tool(
            "submit_package",
            "把最新稿件组装成发布包（article.md、meta.json）。",
            params({"title": {"type": "string"}}, []),
            submit_package,
            closing=True,
        )
    ]
