"""Native chat adapters using backend configuration only."""

import asyncio
import json
import os
from collections.abc import Mapping
from typing import Any

import httpx
from pydantic import SecretStr

from backend.llm.types import (
    ChatProvider, ChatRequest, ChatResponse, ProviderError, ProviderName, ToolCall, ToolRequest,
)


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


class _HTTPProvider:
    name: ProviderName
    url: str

    def __init__(self, model: str, timeout: float, transport: httpx.AsyncBaseTransport | None):
        self.model = model
        self.timeout = timeout
        self.transport = transport

    def headers(self) -> dict[str, str]:
        return {}

    def options(self, request: ChatRequest) -> dict[str, Any]:
        raise NotImplementedError

    def unpack(self, data: dict[str, Any]) -> tuple[dict[str, Any], str]:
        raise NotImplementedError

    async def _send(self, request: ChatRequest) -> tuple[dict[str, Any], str]:
        payload = {
            "model": self.model, "messages": [m.model_dump() for m in request.messages],
            "stream": False, **self.options(request),
        }
        if isinstance(request, ToolRequest):
            payload["tools"] = [{"type": "function", "function": tool.model_dump()}
                                for tool in request.tools]
            if self.name == "groq":
                payload["tool_choice"] = "required"
                payload["parallel_tool_calls"] = False
        try:
            async with asyncio.timeout(self.timeout), httpx.AsyncClient(
                timeout=self.timeout, transport=self.transport, trust_env=False, follow_redirects=False,
            ) as client:
                response = await client.post(self.url, json=payload, headers=self.headers())
        except (TimeoutError, httpx.TimeoutException):
            raise ProviderError("timeout") from None
        except httpx.HTTPError:
            raise ProviderError("unavailable") from None

        if response.status_code in (401, 403):
            raise ProviderError("authentication")
        if response.status_code == 429:
            raise ProviderError("rate_limit")
        if response.is_server_error:
            raise ProviderError("unavailable")
        if not response.is_success:
            raise ProviderError("rejected")

        try:
            data = json.loads(response.content, object_pairs_hook=unique_object)
            if not isinstance(data, dict) or "error" in data:
                raise ValueError
            message, reason = self.unpack(data)
            if message["role"] != "assistant" or "function_call" in message:
                raise ValueError
            return message, reason
        except (KeyError, IndexError, TypeError, ValueError, RecursionError):
            raise ProviderError("invalid_response") from None

    async def tool_call(self, request: ToolRequest) -> ToolCall:
        message, reason = await self._send(request)
        try:
            calls = message["tool_calls"]
            if not isinstance(calls, list) or len(calls) != 1:
                raise ValueError
            call = calls[0]
            if not isinstance(call, dict) or call.get("type", "function") != "function":
                raise ValueError
            function = call["function"]
            args = function["arguments"]
            if self.name == "groq":
                if reason != "tool_calls" or not isinstance(args, str):
                    raise ValueError
                args = json.loads(args, object_pairs_hook=unique_object)
            elif reason != "stop":
                raise ValueError
            result = ToolCall(name=function["name"], arguments=args)
            if not any(tool.name == result.name for tool in request.tools):
                raise ValueError
            return result
        except (KeyError, TypeError, ValueError, RecursionError):
            raise ProviderError("invalid_response") from None

    async def chat(self, request: ChatRequest) -> ChatResponse:
        message, reason = await self._send(request)
        try:
            if message.get("tool_calls"):
                raise ValueError
            return ChatResponse(provider=self.name, model=self.model,
                                content=message["content"], finish_reason=reason)
        except (KeyError, IndexError, TypeError, ValueError):
            raise ProviderError("invalid_response") from None


class _Groq(_HTTPProvider):
    name = "groq"
    url = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, model: str, timeout: float, transport: httpx.AsyncBaseTransport | None,
                 key: SecretStr):
        super().__init__(model, timeout, transport)
        self._key = key

    def headers(self) -> dict[str, str]:
        return {"Authorization": "Bearer " + self._key.get_secret_value()}

    def options(self, request: ChatRequest) -> dict[str, Any]:
        return {"max_completion_tokens": request.max_tokens, "temperature": request.temperature}

    def unpack(self, data: dict[str, Any]) -> tuple[dict[str, Any], str]:
        if not isinstance(data["choices"], list) or len(data["choices"]) != 1:
            raise ValueError
        choice = data["choices"][0]
        return choice["message"], choice["finish_reason"]


class _Ollama(_HTTPProvider):
    name = "ollama"
    url = "http://127.0.0.1:11434/api/chat"

    def options(self, request: ChatRequest) -> dict[str, Any]:
        return {"options": {"num_predict": request.max_tokens, "temperature": request.temperature}}

    def unpack(self, data: dict[str, Any]) -> tuple[dict[str, Any], str]:
        if data["done"] is not True:
            raise ValueError
        return data["message"], data["done_reason"]


def get_provider(env: Mapping[str, str] | None = None, *,
                 transport: httpx.AsyncBaseTransport | None = None) -> ChatProvider:
    """Resolve one provider on demand. Never switch destinations after a failure."""
    settings = os.environ if env is None else env
    name = settings.get("URVI_LLM_PROVIDER", "ollama").strip().lower()
    try:
        timeout = float(settings.get("URVI_LLM_TIMEOUT_SECONDS", "60"))
    except ValueError:
        raise ProviderError("configuration") from None
    if not 0 < timeout <= 300:
        raise ProviderError("configuration")
    if name == "ollama":
        model = settings.get("OLLAMA_MODEL", "qwen2.5:3b").strip()
        if model and not model.lower().endswith((":cloud", "-cloud")):
            return _Ollama(model, timeout, transport)
    if name == "groq":
        key = settings.get("GROQ_API_KEY", "").strip()
        model = settings.get("GROQ_MODEL", "").strip()
        if model and key and key.isascii() and key.isprintable() and " " not in key:
            return _Groq(model, timeout, transport, SecretStr(key))
    raise ProviderError("configuration")
