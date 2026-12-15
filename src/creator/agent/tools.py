"""Tool contract for the agent loop: a name, a JSON schema and an async handler."""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any


class ToolError(Exception):
    """A tool failure the model can read and react to; never contains credentials."""


@dataclass
class ToolContext:
    """Per-call context. `state` is shared by every tool of one agent run."""

    agent: str
    state: dict[str, Any]
    remaining_seconds: Callable[[], float]
    emit: Callable[[str, dict], None]


Handler = Callable[[ToolContext, dict], Awaitable[Any]]


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    handler: Handler
    # Tools still offered in the final minutes, when only finishing work is allowed.
    closing: bool = False
    # Maximum characters of the result placed into the model context.
    result_chars: int = 8000

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def params(properties: dict, required: list[str] | None = None) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": required if required is not None else list(properties),
        "additionalProperties": False,
    }


@dataclass
class ToolSet:
    tools: dict[str, Tool] = field(default_factory=dict)

    def add(self, *tools: Tool) -> "ToolSet":
        for tool in tools:
            if tool.name in self.tools:
                raise ValueError(f"Duplicate tool: {tool.name}")
            self.tools[tool.name] = tool
        return self

    def only(self, names: list[str]) -> "ToolSet":
        return ToolSet({name: self.tools[name] for name in names if name in self.tools})

    def schemas(self, closing_only: bool = False) -> list[dict]:
        return [t.schema() for t in self.tools.values() if t.closing or not closing_only]

    def get(self, name: str) -> Tool | None:
        return self.tools.get(name)


def render_result(value: Any, limit: int) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n…[已截断，原长{len(text)}字符；需要时用对应读取工具查看完整内容]"
