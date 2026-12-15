"""OpenAI-compatible Chat Completions client."""

from __future__ import annotations

import asyncio
import json
import math
import time
from collections.abc import Callable

import httpx

from creator.agent.types import Completion, ProviderError
from creator.core.settings import Settings


class OpenAICompat:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport

    def status(self) -> dict:
        return {
            "provider": "openai_compat",
            "base_url": self.settings.api_base_url,
            "key_configured": bool(self.settings.api_key),
            "model": self.settings.model,
        }

    async def models(self) -> list[dict]:
        return [{"id": self.settings.model}]

    async def complete(
        self,
        *,
        model: str,
        messages: list[dict],
        tools: list[dict] | None = None,
        max_output_tokens: int = 4096,
        timeout: float = 120,
        on_text: Callable[[str], None] | None = None,
    ) -> Completion:
        if not self.settings.api_key:
            raise ProviderError(
                "missing_provider_key",
                "Set CREATOR_API_KEY in .env (OpenAI-compatible).",
                503,
            )
        if (
            not isinstance(model, str)
            or not model.strip()
            or type(max_output_tokens) is not int
            or max_output_tokens < 1
            or isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ProviderError("invalid_completion_request", "Invalid model request limits.", 400)
        payload = {
            "model": model,
            "messages": [
                {k: v for k, v in message.items() if k != "_provider_items"} for message in messages
            ],
            "max_completion_tokens": max_output_tokens,
        }
        if tools:
            payload["tools"] = tools
        started = time.monotonic()
        try:
            async with (
                asyncio.timeout(timeout),
                httpx.AsyncClient(
                    timeout=timeout,
                    trust_env=False,
                    follow_redirects=False,
                    transport=self.transport,
                ) as client,
            ):
                response = await client.post(
                    self.settings.api_base_url + "/chat/completions",
                    headers={"Authorization": f"Bearer {self.settings.api_key}"},
                    json=payload,
                )
                body = response.json() if response.content else {}
        except (httpx.TimeoutException, TimeoutError) as error:
            raise ProviderError("provider_timeout", "Model request timed out.", 504) from error
        except httpx.HTTPError as error:
            raise ProviderError(
                "provider_unreachable", "Model service unreachable.", 502
            ) from error
        except ValueError as error:
            raise ProviderError(
                "provider_invalid_response", "Model response was not JSON.", 502
            ) from error
        if response.status_code >= 400:
            message = body.get("error", {}).get("message") if isinstance(body, dict) else None
            raise ProviderError(
                "provider_http_error",
                message or f"Model HTTP {response.status_code}.",
                response.status_code if response.status_code < 600 else 502,
            )
        try:
            choice = body["choices"][0]
            message = choice["message"]
            tool_calls = []
            for item in message.get("tool_calls") or []:
                tool_calls.append(
                    {
                        "id": item["id"],
                        "type": "function",
                        "function": {
                            "name": item["function"]["name"],
                            "arguments": item["function"].get("arguments") or "{}",
                        },
                    }
                )
            content = message.get("content")
            if content is not None and not isinstance(content, str):
                content = json.dumps(content, ensure_ascii=False)
            return Completion(
                model=body.get("model") or model,
                content=content,
                tool_calls=tool_calls,
                finish_reason=choice.get("finish_reason") or "stop",
                usage=body.get("usage") or {},
                elapsed_ms=int((time.monotonic() - started) * 1000),
                request_id=response.headers.get("x-request-id"),
            )
        except (KeyError, TypeError, IndexError) as error:
            raise ProviderError(
                "provider_invalid_response", "Unexpected completion shape.", 502
            ) from error
