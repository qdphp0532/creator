"""Model-driven tool loop.

One AgentLoop is one agent with its own context. It keeps calling the model until the
model stops calling tools or calls `finish`, or the deadline arrives. Tool calls in a
single model turn run concurrently, so a model can fan out sub-agents in parallel.
"""

import asyncio
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from creator.agent.tools import Tool, ToolContext, ToolError, ToolSet, render_result
from creator.agent.types import ChatProvider, ProviderError

# An invalid completion (a garbled or cut-off reply) is usually one bad answer, not a dead
# model: retry it once, then fall back like any other transient failure.
RETRYABLE = {
    "provider_timeout",
    "provider_unreachable",
    "provider_http_error",
    "provider_invalid_response",
}
FINISH = "finish"


class _OutOfTime(Exception):
    """A call cut short by the agent's own deadline, not by the provider."""


@dataclass
class Nudge:
    """A one-time reminder injected when `when(loop)` first becomes true."""

    key: str
    when: Callable[["AgentLoop"], bool]
    text: Callable[["AgentLoop"], str]


@dataclass
class AgentResult:
    status: str  # finished | answered | wrapped | deadline | failed
    text: str
    finish_args: dict = field(default_factory=dict)
    turns: int = 0
    usage: dict = field(default_factory=dict)
    error: str | None = None
    models: dict = field(default_factory=dict)


class AgentLoop:
    def __init__(
        self,
        *,
        name: str,
        provider: ChatProvider,
        model: str | list[str],
        system: str,
        tools: ToolSet,
        deadline: float,
        state: dict | None = None,
        emit: Callable[[str, dict], None] | None = None,
        nudges: list[Nudge] | None = None,
        closing_seconds: float = 150,
        max_output_tokens: int = 16000,
        call_timeout: float = 600,
        context_chars: int = 260000,
        keep_recent_tools: int = 8,
        wrap_up: str | None = None,
        wrap_up_seconds: float = 150,
        on_text: Callable[[str], None] | None = None,
    ):
        self.name = name
        self.provider = provider
        # First model is preferred; the rest take over on rate limits, timeouts or outages.
        self.models = [model] if isinstance(model, str) else list(model)
        if not self.models:
            raise ValueError("AgentLoop needs at least one model.")
        self.model = self.models[0]
        self.models_used: dict[str, int] = {}
        self.empty_truncations = 0
        self.system = system
        self.tools = tools
        self.deadline = deadline
        self.state = state if state is not None else {}
        self.emit = emit or (lambda kind, data: None)
        self.nudges = nudges or []
        self.closing_seconds = closing_seconds
        self.max_output_tokens = max_output_tokens
        self.call_timeout = call_timeout
        self.context_chars = context_chars
        self.keep_recent_tools = keep_recent_tools
        # When time runs out, one tool-free call turns what the agent has done into a report
        # instead of throwing it away. It may run up to wrap_up_seconds past the deadline.
        self.wrap_up = wrap_up
        self.wrap_up_seconds = wrap_up_seconds
        # Optional live view of the model's reply text, for a person watching (chat).
        self.on_text = on_text
        self.messages: list[dict] = []
        self.turns = 0
        self.tool_counts: dict[str, int] = {}
        self.fired: set[str] = set()
        self.usage: dict[str, int] = {}
        self.started = time.monotonic()

    # -- time -------------------------------------------------------------------------------
    def remaining(self) -> float:
        return self.deadline - time.monotonic()

    def elapsed_fraction(self) -> float:
        total = self.deadline - self.started
        return 1.0 if total <= 0 else (time.monotonic() - self.started) / total

    def closing(self) -> bool:
        return self.remaining() <= self.closing_seconds

    # -- main loop --------------------------------------------------------------------------
    async def run(self, task: str | list) -> AgentResult:
        self.messages = [
            {"role": "system", "content": self.system},
            {"role": "user", "content": task},
        ]
        self.emit("agent.started", {"agent": self.name, "model": self.model})
        last_text = ""
        while True:
            if self.remaining() <= 5:
                return await self._out_of_time(last_text)
            self._apply_nudges()
            self._compact()
            closing = self.closing()
            schemas = self.tools.schemas(closing_only=closing)
            try:
                completion = await self._complete(schemas)
            except _OutOfTime:
                return await self._out_of_time(last_text)
            except ProviderError as error:
                self.emit("agent.failed", {"agent": self.name, "error": error.code})
                return self._result("failed", last_text, error=f"{error.code}: {error}")
            self.turns += 1
            counters = token_counters(completion.usage)
            for key, value in counters.items():
                self.usage[key] = self.usage.get(key, 0) + value
            # One record per model call: what this turn cost and how big the transcript was,
            # so a long article's spend can be traced to a turn instead of only to its total.
            self.emit(
                "agent.usage",
                {
                    "agent": self.name,
                    "model": self.model,
                    "turn": self.turns,
                    "usage": counters,
                    "context_chars": self.context_size(),
                },
            )
            assistant: dict[str, Any] = {"role": "assistant", "content": completion.content}
            if completion.tool_calls:
                assistant["tool_calls"] = completion.tool_calls
            if completion.continuation:
                assistant["_provider_items"] = completion.continuation
            self.messages.append(assistant)
            if completion.content:
                last_text = completion.content
                self.emit("agent.text", {"agent": self.name, "text": completion.content})
            if completion.finish_reason == "length" and not completion.tool_calls:
                empty = not (completion.content or "").strip()
                self.emit(
                    "agent.truncated", {"agent": self.name, "model": self.model, "empty": empty}
                )
                # A model that keeps spending the whole budget on hidden reasoning will not
                # recover by being asked again; hand the conversation to the next model.
                self.empty_truncations = self.empty_truncations + 1 if empty else 0
                if self.empty_truncations >= 2 and self._switch_model("empty_truncation"):
                    self.empty_truncations = 0
                self.messages.append(
                    {
                        "role": "user",
                        "content": "[系统] 上一条输出被截断。少想一点，直接给结论或调用工具；"
                        "长内容通过工具保存（例如 save_draft），不要在回复里直接输出长文。",
                    }
                )
                continue
            self.empty_truncations = 0
            if not completion.tool_calls:
                self.emit("agent.answered", {"agent": self.name})
                return self._result("answered", last_text)
            finished = await self._run_tools(completion.tool_calls, closing)
            if finished is not None:
                self.emit("agent.finished", {"agent": self.name})
                return self._result("finished", last_text, finish_args=finished)

    async def _out_of_time(self, last_text: str) -> AgentResult:
        self.emit("agent.deadline", {"agent": self.name})
        if not self.wrap_up:
            return self._result("deadline", last_text)
        self._compact(force=True)
        self.messages.append({"role": "user", "content": "[系统] " + self.wrap_up})
        for model in dict.fromkeys([self.model, *self.models[self.models.index(self.model) + 1 :]]):
            try:
                completion = await self.provider.complete(
                    model=model,
                    messages=self.messages,
                    tools=None,
                    max_output_tokens=self.max_output_tokens,
                    timeout=self.wrap_up_seconds,
                )
            except ProviderError as error:
                self.emit(
                    "agent.wrap_up_failed",
                    {"agent": self.name, "model": model, "error": error.code},
                )
                if error.code not in RETRYABLE:
                    break
                continue
            self.models_used[model] = self.models_used.get(model, 0) + 1
            for key, value in token_counters(completion.usage).items():
                self.usage[key] = self.usage.get(key, 0) + value
            if (completion.content or "").strip():
                self.emit("agent.wrapped", {"agent": self.name, "model": model})
                return self._result("wrapped", completion.content)
            break
        return self._result("deadline", last_text)

    def _result(self, status, text, *, finish_args=None, error=None) -> AgentResult:
        return AgentResult(
            status=status,
            text=text,
            finish_args=finish_args or {},
            turns=self.turns,
            usage=dict(self.usage),
            error=error,
            models=dict(self.models_used),
        )

    async def _complete(self, schemas: list[dict]):
        """Retry a transient error once on the current model, then move down the fallback
        chain. A timeout switches at once: waiting out a second slow call on the same model
        can cost a sub-agent its whole budget."""
        failures = 0
        while True:
            timeout = max(10.0, min(self.call_timeout, self.remaining() - 3))
            streamed = []
            extra = {}
            if self.on_text is not None:

                def forward(text: str, streamed=streamed) -> None:
                    streamed.append(text)
                    self.on_text(text)

                extra["on_text"] = forward
            try:
                completion = await self.provider.complete(
                    model=self.model,
                    messages=self.messages,
                    tools=schemas or None,
                    max_output_tokens=self.max_output_tokens,
                    timeout=timeout,
                    **extra,
                )
                self.models_used[self.model] = self.models_used.get(self.model, 0) + 1
                return completion
            except ProviderError as error:
                if streamed:
                    # Text already shown belongs to a reply that will be redone.
                    self.emit("agent.stream_reset", {"agent": self.name})
                if error.code == "provider_timeout" and self.remaining() < 30:
                    raise _OutOfTime from error
                if error.code not in RETRYABLE or self.remaining() < 30:
                    raise
                failures += 1
                if error.code == "provider_timeout" or failures >= 2:
                    if not self._switch_model(error.code):
                        raise
                    failures = 0
                    continue
                self.emit(
                    "agent.retry", {"agent": self.name, "model": self.model, "error": error.code}
                )
                await asyncio.sleep(2)

    def _switch_model(self, reason: str) -> bool:
        position = self.models.index(self.model)
        if position + 1 >= len(self.models):
            return False
        previous, self.model = self.model, self.models[position + 1]
        self.emit(
            "agent.model_switched",
            {"agent": self.name, "from": previous, "to": self.model, "error": reason},
        )
        return True

    async def _run_tools(self, calls: list[dict], closing: bool) -> dict | None:
        async def one(call) -> tuple[dict, str, dict | None]:
            name = call["function"]["name"]
            tool = self.tools.get(name)
            try:
                args = json.loads(call["function"]["arguments"] or "{}")
            except ValueError:
                args = None
            if tool is None or (closing and not tool.closing):
                return call, f"错误：工具 {name} 当前不可用。", None
            if not isinstance(args, dict):
                return call, "错误：参数不是 JSON 对象。", None
            self.tool_counts[name] = self.tool_counts.get(name, 0) + 1
            self.emit("tool.started", {"agent": self.name, "tool": name, "args": _preview(args)})
            started = time.monotonic()
            try:
                value = await self._invoke(tool, args)
            except ToolError as error:
                self.emit("tool.failed", {"agent": self.name, "tool": name, "error": str(error)})
                return call, f"错误：{error}", None
            except Exception as error:  # noqa: BLE001 - a tool bug must not kill the agent
                self.emit(
                    "tool.failed",
                    {"agent": self.name, "tool": name, "error": type(error).__name__},
                )
                return call, f"错误：工具内部异常 {type(error).__name__}: {error}"[:600], None
            self.emit(
                "tool.completed",
                {"agent": self.name, "tool": name, "seconds": round(time.monotonic() - started, 1)},
            )
            finished = args if name == FINISH else None
            return call, render_result(value, tool.result_chars), finished

        results = await asyncio.gather(*(one(call) for call in calls))
        finished = None
        for call, text, done in results:
            self.messages.append({"role": "tool", "tool_call_id": call["id"], "content": text})
            if done is not None:
                finished = done
        # A large parallel batch can finish after the last pre-call check. Apply due reminders
        # once its results are in, before the model plans another batch of tool calls.
        self._apply_nudges()
        return finished

    async def _invoke(self, tool: Tool, args: dict) -> Any:
        context = ToolContext(
            agent=self.name, state=self.state, remaining_seconds=self.remaining, emit=self.emit
        )
        budget = max(5.0, self.remaining() - 2)
        try:
            async with asyncio.timeout(budget):
                return await tool.handler(context, args)
        except TimeoutError:
            raise ToolError("工具执行超时（任务剩余时间不足）。") from None

    # -- harness reminders and context ------------------------------------------------------
    def _apply_nudges(self) -> None:
        notes = []
        for nudge in self.nudges:
            if nudge.key not in self.fired and nudge.when(self):
                self.fired.add(nudge.key)
                notes.append(nudge.text(self))
        if self.closing() and "closing" not in self.fired:
            self.fired.add("closing")
            notes.append(
                f"剩余约{int(self.remaining())}秒，只开放收尾工具。立即用现有材料完成交付。"
            )
        if notes:
            self.emit("agent.nudge", {"agent": self.name, "notes": notes})
            self.messages.append({"role": "user", "content": "[系统提醒] " + " ".join(notes)})

    def context_size(self) -> int:
        """Characters of transcript resent with the next model call."""
        return sum(len(str(m.get("content") or "")) for m in self.messages)

    def _compact(self, force: bool = False) -> None:
        """Shrink old tool outputs once the transcript grows too large; files keep originals.

        `force` also shrinks when under the limit, keeping fewer recent results, so a last
        call made after the deadline is small and quick."""
        size = self.context_size()
        if size <= self.context_chars and not force:
            return
        keep = 2 if force else self.keep_recent_tools
        tool_indexes = [i for i, m in enumerate(self.messages) if m["role"] == "tool"]
        for index in tool_indexes[:-keep]:
            content = self.messages[index]["content"]
            if len(content) > 600:
                self.messages[index]["content"] = (
                    content[:500] + "\n…[早期工具结果已压缩；完整内容已保存，可用读取工具回看]"
                )
        self.emit("agent.compacted", {"agent": self.name, "before_chars": size})


def token_counters(usage: dict) -> dict:
    """Flat token counters. Providers report cache hits nested under prompt_tokens_details;
    flatten them so a job's cost and cache rate can be read from one place."""
    flat = {key: value for key, value in usage.items() if type(value) is int}
    for value in usage.values():
        if isinstance(value, dict):
            flat.update(
                {
                    key: count
                    for key, count in value.items()
                    if type(count) is int and key not in flat
                }
            )
    return flat


def _preview(args: dict) -> dict:
    preview = {}
    for key, value in args.items():
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        preview[key] = text if len(text) <= 120 else text[:120] + "…"
    return preview


def finish_tool(description: str, parameters: dict) -> Tool:
    async def handler(context: ToolContext, args: dict) -> str:
        return "已记录，任务结束。"

    return Tool(FINISH, description, parameters, handler, closing=True)
