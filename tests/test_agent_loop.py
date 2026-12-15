"""Sanity check that the ported agent loop still finishes with tools."""

from __future__ import annotations

import asyncio
import json
import time

from creator.agent.loop import AgentLoop, finish_tool
from creator.agent.tools import ToolSet, params
from creator.agent.types import Completion


def test_finish_path():
    class Script:
        async def complete(self, *, messages, tools=None, **kwargs):
            if sum(1 for m in messages if m["role"] == "assistant") == 0:
                return Completion(
                    model="m",
                    content=None,
                    tool_calls=[
                        {
                            "id": "1",
                            "type": "function",
                            "function": {
                                "name": "finish",
                                "arguments": json.dumps({"summary": "done"}),
                            },
                        }
                    ],
                    finish_reason="tool_calls",
                    usage={},
                    elapsed_ms=1,
                )
            return Completion(
                model="m",
                content="x",
                tool_calls=[],
                finish_reason="stop",
                usage={},
                elapsed_ms=1,
            )

    loop = AgentLoop(
        name="t",
        provider=Script(),
        model="m",
        system="s",
        tools=ToolSet().add(finish_tool("end", params({"summary": {"type": "string"}}))),
        deadline=time.monotonic() + 30,
        closing_seconds=5,
    )
    result = asyncio.run(loop.run("go"))
    assert result.status == "finished"
    assert result.finish_args["summary"] == "done"
