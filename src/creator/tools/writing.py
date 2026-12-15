from creator.agent.tools import Tool, ToolError, params
from creator.pipeline.workspace import Workspace

OUTLINE_FIELDS = {
    "insight": {"type": "string"},
    "sections": {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "point": {"type": "string"},
                "material": {"type": "string"},
            },
            "required": ["point"],
            "additionalProperties": False,
        },
    },
    "opening": {"type": "string"},
    "ending": {"type": "string"},
    "note": {"type": "string"},
}


def tools(workspace: Workspace) -> list[Tool]:
    async def save_outline(ctx, args):
        if len(args.get("sections") or []) < 2:
            raise ToolError("sections 至少两段。")
        if len((args.get("opening") or "").strip()) < 20:
            raise ToolError("opening 要写出开头样段，至少两三句。")
        record = workspace.save_outline({**args, "by": ctx.agent})
        ctx.state["outline_version"] = record["version"]
        return {"saved_version": record["version"], "next": "按构思写全文，save_draft。"}

    async def read_outline(ctx, args):
        outline = workspace.latest_outline()
        if outline is None:
            raise ToolError("还没有构思稿。")
        return outline

    async def save_draft(ctx, args):
        body = args["body"].strip()
        if len(body) < 200:
            raise ToolError("正文太短，请保存完整稿件。")
        titles = args.get("titles") or []
        if not titles:
            raise ToolError("至少给一个标题 titles。")
        meta = {
            "titles": titles,
            "summary": args.get("summary", ""),
            "tags": args.get("tags") or [],
            "note": args.get("note", ""),
            "by": ctx.agent,
        }
        record = workspace.save_draft(body, meta)
        ctx.state["draft_version"] = record["version"]
        return {
            "saved_version": record["version"],
            "chars": record["chars"],
            "next": "检查无误后 submit_package，再 finish。",
        }

    async def read_draft(ctx, args):
        latest = workspace.latest_draft()
        if latest is None:
            raise ToolError("还没有正文。")
        body, meta = latest
        return {"body": body, "meta": meta}

    return [
        Tool(
            "save_outline",
            "保存写作构思：洞见、分段、开头样段。",
            params(OUTLINE_FIELDS, ["insight", "sections", "opening"]),
            save_outline,
        ),
        Tool("read_outline", "读取最新构思。", params({}), read_outline),
        Tool(
            "save_draft",
            "保存完整 Markdown 正文与标题候选。",
            params(
                {
                    "body": {"type": "string"},
                    "titles": {"type": "array", "items": {"type": "string"}},
                    "summary": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "note": {"type": "string"},
                },
                ["body", "titles"],
            ),
            save_draft,
        ),
        Tool("read_draft", "读取最新正文。", params({}), read_draft),
    ]
