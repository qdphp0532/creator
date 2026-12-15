"""Reference materials the writer can list and read."""

from creator.agent.tools import Tool, ToolError, params
from creator.pipeline.workspace import Workspace


def tools(workspace: Workspace) -> list[Tool]:
    async def list_sources(ctx, args):
        items = workspace.sources()
        return {
            "count": len(items),
            "sources": items,
            "next": "有材料时先 read_source 读全文，再 save_outline。"
            if items
            else "还没有参考材料，可凭 brief 与公开常识写，不要编造亲身经历。",
        }

    async def read_source(ctx, args):
        try:
            record = workspace.source(args["source_id"])
        except LookupError as error:
            raise ToolError(str(error)) from None
        return record

    async def save_source(ctx, args):
        try:
            record = workspace.save_source(
                title=args["title"],
                body=args["body"],
                kind=args.get("kind") or "note",
                url=args.get("url") or "",
                by=ctx.agent,
            )
        except ValueError as error:
            raise ToolError(str(error)) from None
        return {"id": record["id"], "title": record["title"], "chars": record["chars"]}

    return [
        Tool(
            "list_sources",
            "列出本篇已有的参考材料（标题与字数）。写之前先看有没有材料。",
            params({}),
            list_sources,
        ),
        Tool(
            "read_source",
            "读取一条参考材料的全文。",
            params({"source_id": {"type": "string"}}),
            read_source,
        ),
        Tool(
            "save_source",
            "把一段值得保留的材料存进本篇来源库（主笔整理时用）。",
            params(
                {
                    "title": {"type": "string"},
                    "body": {"type": "string"},
                    "kind": {"type": "string"},
                    "url": {"type": "string"},
                },
                ["title", "body"],
            ),
            save_source,
        ),
    ]
