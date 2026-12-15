"""Contracts between the agent loop and model providers."""

from dataclasses import dataclass, field
from typing import Any, Protocol


class ProviderError(Exception):
    """Provider adapters must supply a safe message without credentials or raw responses."""

    def __init__(self, code: str, message: str, status: int = 502):
        super().__init__(message)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class Completion:
    model: str
    content: str | None
    tool_calls: list[dict[str, Any]]
    finish_reason: str
    usage: dict[str, Any]
    elapsed_ms: int
    request_id: str | None = None
    # Opaque native items are forwarded in memory only; never persisted or displayed.
    continuation: list[dict[str, Any]] = field(default_factory=list, repr=False)


class ChatProvider(Protocol):
    async def models(self) -> list[dict]: ...

    async def complete(
        self,
        *,
        model: str,
        messages: list[dict],
        tools: list[dict] | None = None,
        max_output_tokens: int = 4096,
        timeout: float = 120,
    ) -> Completion: ...
