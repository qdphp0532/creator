"""Scripted model used by smoke tests (no network)."""

from __future__ import annotations

import json

from creator.agent.types import Completion

SAMPLE_BODY = """厨房里最怕的不是贵，是老人要记一堆按钮。

选电饭煲，先看两件事：会不会自己煮好保温，以及内胆好不好洗。容量按家里常住人口估，两人三升左右就够，买太大反而夹生或干锅。

操作面板认字要大、步骤要少。预约和保温是刚需，花式菜单可以后置。内胆优先厚一点的涂层或不粘，倒饭少糊底。

如果只要「加水按一下」，不必追IH和高端蒸汽；把预算留给好清洗和稳定的温控。网友常反馈的问题是蒸汽口难刷和涂层掉，下单前对一下清洁方式。

结论：先满足少操作和好洗，再谈口感升级。
"""

SAMPLE_MATERIAL = (
    "适老化选购要点：优先实体大键与一键煮饭；触摸屏与 App 对老人负担大。"
    "内胆与蒸汽阀应可拆洗；容量宁小勿大，两人常见 3 升。"
    "不要编造具体品牌的实测数据；以可当场验证的操作与清洁为准。"
)


def call(name: str, args: dict) -> dict:
    return {
        "id": f"call_{name}",
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)},
    }


def reply(*, content: str | None = None, calls: list | None = None) -> Completion:
    return Completion(
        model="fake",
        content=content,
        tool_calls=calls or [],
        finish_reason="tool_calls" if calls else "stop",
        usage={"prompt_tokens": 10, "completion_tokens": 5},
        elapsed_ms=1,
    )


class FakeWriter:
    """Happy path: optional list/read sources → outline → draft → package → finish."""

    def __init__(self):
        self.listed_sources = False
        self.read_source_ids: list[str] = []

    async def models(self):
        return [{"id": "fake"}]

    async def complete(
        self, *, model, messages, tools=None, max_output_tokens=4096, timeout=120, **kwargs
    ):
        turn = sum(1 for m in messages if m["role"] == "assistant")
        system = messages[0]["content"] if messages else ""
        has_materials = "条参考材料" in system

        if has_materials and not self.listed_sources:
            self.listed_sources = True
            return reply(calls=[call("list_sources", {})])

        if has_materials and self.listed_sources and not self.read_source_ids:
            # After list_sources tool result, read the first source id from tool message.
            source_id = None
            for message in reversed(messages):
                if message.get("role") != "tool":
                    continue
                try:
                    payload = json.loads(message["content"])
                except (TypeError, ValueError):
                    continue
                items = payload.get("sources") or []
                if items:
                    source_id = items[0]["id"]
                    break
            if source_id:
                self.read_source_ids.append(source_id)
                return reply(calls=[call("read_source", {"source_id": source_id})])

        # Count "writing" turns after material steps.
        writing_turn = turn
        if has_materials:
            writing_turn = max(0, turn - (1 + len(self.read_source_ids)))

        if writing_turn == 0:
            return reply(
                calls=[
                    call(
                        "save_outline",
                        {
                            "insight": "少操作和好洗比花式菜单重要",
                            "sections": [
                                {"point": "容量与场景", "material": "常住人口"},
                                {"point": "操作与清洁", "material": "面板与内胆"},
                            ],
                            "opening": "厨房里最怕的不是贵，是老人要记一堆按钮。选电饭煲先看会不会自己煮好。",
                            "ending": "先满足少操作和好洗。",
                        },
                    )
                ]
            )
        if writing_turn == 1:
            return reply(
                calls=[
                    call(
                        "save_draft",
                        {
                            "body": SAMPLE_BODY,
                            "titles": ["老人用的电饭煲，先看这两点"],
                            "summary": "少操作、好清洗优先。",
                            "tags": ["家电", "电饭煲"],
                        },
                    )
                ]
            )
        if writing_turn == 2:
            return reply(calls=[call("submit_package", {})])
        return reply(calls=[call("finish", {"summary": "已提交发布包"})])
