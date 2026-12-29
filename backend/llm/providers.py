"""Native chat adapters using backend configuration only."""

import asyncio
import os
from collections.abc import Mapping
from typing import Any

import httpx
from pydantic import SecretStr

from backend.llm.types import ChatProvider, ChatRequest, ChatResponse, ProviderError, ProviderName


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

    async def chat(self, request: ChatRequest) -> ChatResponse:
        payload = {
            "model": self.model, "messages": [m.model_dump() for m in request.messages],
            "stream": False, **self.options(request),
        }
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
            data = response.json()
            if not isinstance(data, dict) or "error" in data:
                raise ValueError
            message, reason = self.unpack(data)
            if message["role"] != "assistant" or message.get("tool_calls"):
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
