"""Native provider proposals and server-side execution are separate trust boundaries."""

import json
from secrets import token_hex
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock

import httpx

from backend.agents.tools import REGISTRY, execute, propose
from backend.llm import ProviderError, ToolCall, get_provider
from backend.models import Role


class ToolTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.groq = {"URVI_LLM_PROVIDER": "groq", "GROQ_MODEL": "test", "GROQ_API_KEY": token_hex(16)}

    async def test_native_groq_call(self) -> None:
        def respond(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            self.assertEqual(body["tool_choice"], "required")
            self.assertFalse(body["parallel_tool_calls"])
            self.assertFalse(body["stream"])
            self.assertEqual(body["messages"][-1]["content"], "booking status")
            names = {tool["function"]["name"] for tool in body["tools"]}
            self.assertEqual(names, {"farm_profile", "find_fertilizer", "farmer_bookings", "farmer_help"})
            function = {"name": "farmer_bookings", "arguments": '{"purpose":"bookings"}'}
            message = {"role": "assistant", "content": None,
                       "tool_calls": [{"type": "function", "function": function}]}
            return httpx.Response(200, json={"choices": [{"message": message, "finish_reason": "tool_calls"}]})

        provider = get_provider(self.groq, transport=httpx.MockTransport(respond))
        call = await propose(provider, Role.kisan, ["booking", "status"])
        self.assertEqual(call, ToolCall(name="farmer_bookings", arguments={"purpose": "bookings"}))

    async def test_native_ollama_call(self) -> None:
        def respond(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            self.assertNotIn("tool_choice", body)
            self.assertNotIn("authorization", request.headers)
            names = {tool["function"]["name"] for tool in body["tools"]}
            self.assertEqual(names, {"shop_stock", "shop_bookings", "shop_sales", "shop_help"})
            function = {"name": "shop_stock", "arguments": {"view": "low_stock"}}
            message = {"role": "assistant", "tool_calls": [{"function": function}]}
            return httpx.Response(200, json={"message": message, "done": True, "done_reason": "stop"})

        provider = get_provider({}, transport=httpx.MockTransport(respond))
        call = await propose(provider, Role.vyapari, ["low", "stock"])
        self.assertEqual(call, ToolCall(name="shop_stock", arguments={"view": "low_stock"}))

    async def test_reject_ambiguous_or_invalid_groq_output(self) -> None:
        function = {"name": "farm_profile", "arguments": "{}"}
        valid = {"type": "function", "function": function}
        for reason, calls in [
            ("stop", [valid]), ("length", [valid]), ("tool_calls", []),
            ("tool_calls", [valid, valid]), ("tool_calls", [{"type": "other", "function": function}]),
            ("tool_calls", [{"function": dict(function, name="shop_sales")}]),
            *[("tool_calls", [{"function": dict(function, arguments=value)}])
              for value in ("bad", "[]", "null", {}, '{"purpose":1,"purpose":2}')],
        ]:
            message = {"role": "assistant", "content": "farm_profile", "tool_calls": calls}
            data = {"choices": [{"message": message, "finish_reason": reason}]}
            provider = get_provider(self.groq, transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json=data)))
            with self.assertRaisesRegex(ProviderError, "^invalid_response$"):
                await propose(provider, Role.kisan, ["profile"])

    async def test_reject_incomplete_or_non_native_ollama_output(self) -> None:
        function = {"name": "shop_sales", "arguments": {}}
        for done, reason, calls in [
            (False, "stop", [{"function": function}]), (True, "length", [{"function": function}]),
            (True, "stop", [{"function": dict(function, arguments="{}")}]),
            (True, "stop", [{"function": function}] * 2), (True, "stop", None),
        ]:
            data = {"done": done, "done_reason": reason,
                    "message": {"role": "assistant", "tool_calls": calls, "content": "sales"}}
            provider = get_provider({}, transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json=data)))
            with self.assertRaisesRegex(ProviderError, "^invalid_response$"):
                await propose(provider, Role.vyapari, ["sales"])

    def test_registry_schemas_closed_and_disjoint(self) -> None:
        seen = set()
        for tools in REGISTRY.values():
            for tool in tools:
                self.assertNotIn(tool.name, seen)
                seen.add(tool.name)
                schema = tool.definition().parameters
                self.assertFalse(schema["additionalProperties"])
                self.assertLessEqual(set(schema["properties"]), {"purpose", "view"})

    def test_reject_before_invoking_even_if_handler_exists(self) -> None:
        handler = Mock()
        for name, arguments in [
            ("shop_sales", {}), ("farm_profile", {"account_id": "other"}),
            ("find_fertilizer", {}), ("find_fertilizer", {"purpose": True}),
            ("farmer_bookings", {"purpose": ["cancel"]}),
            ("farmer_bookings", {"purpose": "cancel", "confirmed": True}),
            ("execute_sql", {}), ("record_sale", {}),
        ]:
            call = ToolCall(name=name, arguments=arguments)
            with self.assertRaisesRegex(ProviderError, "^invalid_response$"):
                execute(Role.kisan, call, {name: handler})
        handler.assert_not_called()

    def test_each_allowed_argument_dispatches_once(self) -> None:
        for role, tools in REGISTRY.items():
            for tool in tools:
                properties = tool.definition().parameters["properties"]
                cases = [({key: value}, value) for key, schema in properties.items()
                         for value in schema["enum"]] or [({}, tool.intent)]
                for args, intent in cases:
                    handler = Mock(return_value="ok")
                    call = ToolCall(name=tool.name, arguments=args)
                    self.assertEqual(execute(role, call, {tool.name: handler}), "ok")
                    handler.assert_called_once_with(intent)
