"""Offline contract checks for both text providers."""

import json
import unittest
from secrets import token_hex

import httpx
from pydantic import ValidationError

from backend.llm import ChatRequest, ChatResponse, Message, ProviderError, get_provider


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.groq = {"URVI_LLM_PROVIDER": "groq", "GROQ_MODEL": "test-model",
                     "GROQ_API_KEY": token_hex(16)}
        self.request = ChatRequest(messages=(
            Message(role="system", content="Use everyday Hindi."),
            Message(role="user", content="नमस्ते"),
        ), max_tokens=50, temperature=0)
        self.message = {"role": "assistant", "content": "नमस्ते जी!"}

    def test_config(self) -> None:
        for env in ({"URVI_LLM_PROVIDER": "unknown"}, {"OLLAMA_MODEL": " "},
                    {"OLLAMA_MODEL": "example:cloud"}, {"URVI_LLM_PROVIDER": "groq"},
                    {**self.groq, "GROQ_MODEL": ""}, {**self.groq, "GROQ_API_KEY": " "},
                    {**self.groq, "GROQ_API_KEY": "bad\nheader"},
                    *({"URVI_LLM_TIMEOUT_SECONDS": t} for t in ("0", "nan", "301", "bad"))):
            with self.assertRaisesRegex(ProviderError, "^configuration$"):
                get_provider(env)

    def test_request_validation(self) -> None:
        for fields in ({"messages": []}, {"messages": [{"role": "admin", "content": "x"}]},
                       {"messages": [{"role": "user", "content": " "}]},
                       {"max_tokens": True}, {"temperature": 4}, {"tools": []},
                       {"model": "override"}, {"messages": self.request.messages * 17}):
            with self.assertRaises(ValidationError):
                ChatRequest.model_validate({**self.request.model_dump(), **fields})
        self.assertNotIn("नमस्ते", repr(self.request))

    async def test_groq(self) -> None:
        def respond(req: httpx.Request) -> httpx.Response:
            self.assertEqual(req.method, "POST")
            self.assertEqual(str(req.url), "https://api.groq.com/openai/v1/chat/completions")
            self.assertEqual(req.headers["authorization"], "Bearer " + self.groq["GROQ_API_KEY"])
            self.assertEqual(json.loads(req.content), {
                "messages": self.request.model_dump(mode="json")["messages"],
                "model": "test-model", "stream": False, "max_completion_tokens": 50, "temperature": 0,
            })
            return httpx.Response(200, json={"choices": [
                {"message": self.message, "finish_reason": "stop"}]})

        provider = get_provider(self.groq, transport=httpx.MockTransport(respond))
        self.assertNotIn(self.groq["GROQ_API_KEY"], repr(provider))
        self.assertEqual(await provider.chat(self.request), ChatResponse(
            provider="groq", model="test-model", content="नमस्ते जी!", finish_reason="stop"))

    async def test_local_default_and_model_override(self) -> None:
        def respond(req: httpx.Request) -> httpx.Response:
            self.assertEqual(str(req.url), "http://127.0.0.1:11434/api/chat")
            self.assertNotIn("authorization", req.headers)
            self.assertEqual(json.loads(req.content), {
                "messages": self.request.model_dump(mode="json")["messages"],
                "model": model, "stream": False, "options": {"num_predict": 50, "temperature": 0},
            })
            return httpx.Response(200, json={"message": self.message, "done": True,
                                             "done_reason": "length"})

        for config, model in (({}, "qwen2.5:3b"), ({"OLLAMA_MODEL": "local"}, "local")):
            config["GROQ_API_KEY"] = self.groq["GROQ_API_KEY"]
            provider = get_provider(config, transport=httpx.MockTransport(respond))
            self.assertEqual(await provider.chat(self.request), ChatResponse(
                provider="ollama", model=model, content="नमस्ते जी!", finish_reason="length"))

    async def test_http_failures_never_redirect_retry_or_echo(self) -> None:
        calls = []

        def respond(req: httpx.Request) -> httpx.Response:
            calls.append(req.url.host)
            return httpx.Response(status, headers={"location": "https://example.invalid"},
                                  text=self.groq["GROQ_API_KEY"])

        provider = get_provider(self.groq, transport=httpx.MockTransport(respond))
        for status, code in [(401, "authentication"), (403, "authentication"), (429, "rate_limit"),
                             (500, "unavailable"), (307, "rejected"), (400, "rejected")]:
            calls.clear()
            with self.assertRaisesRegex(ProviderError, f"^{code}$"):
                await provider.chat(self.request)
            self.assertEqual(calls, ["api.groq.com"])

    async def test_transport_errors(self) -> None:
        def fail(req: httpx.Request) -> httpx.Response:
            raise failure("private upstream message")

        for failure, code in [(httpx.ReadTimeout, "timeout"), (httpx.ConnectError, "unavailable")]:
            with self.assertRaisesRegex(ProviderError, f"^{code}$"):
                await get_provider({}, transport=httpx.MockTransport(fail)).chat(self.request)

    async def test_invalid_replies(self) -> None:
        valid = {"done": True, "done_reason": "stop", "message": self.message}
        for config, body in [
            (self.groq, {"choices": []}), (self.groq, {"choices": [{}]}),
            ({}, {**valid, "done": False}), ({}, {**valid, "error": "private"}),
            ({}, {**valid, "message": {"role": "user", "content": "x"}}),
            ({}, {**valid, "message": {**self.message, "content": "  "}}),
            ({}, {**valid, "message": {**self.message, "tool_calls": [{}]}}),
            ({}, {**valid, "done_reason": "unknown"}), ({}, None),
        ]:
            transport = httpx.MockTransport(lambda req: httpx.Response(
                200, content=json.dumps(body) if body else "bad json"))
            with self.assertRaisesRegex(ProviderError, "^invalid_response$"):
                await get_provider(config, transport=transport).chat(self.request)
