from creator.agent.tools import Tool, params
from creator.pipeline.workspace import Workspace


def tools(workspace: Workspace) -> list[Tool]:
    async def save_note(ctx, args):
        note = workspace.add_note(
            {
                "text": args["text"].strip(),
                "kind": args.get("kind") or "point",
                "by": ctx.agent,
            }
        )
        return {"id": note["id"], "saved": True}

    async def list_notes(ctx, args):
        return {"notes": workspace.notes()}

    return [
        Tool(
            "save_note",
            "记下一条对写作有用的判断、事实或结构要点。",
            params(
                {
                    "text": {"type": "string"},
                    "kind": {"type": "string", "description": "point|quote|warning 等"},
                },
                ["text"],
            ),
            save_note,
        ),
        Tool(
            "list_notes",
            "查看已保存的笔记。",
            params({}),
            list_notes,
        ),
    ]
