"""Server-owned tool contracts. Model arguments never select an account or a handler."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, TypeVar

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, ConfigDict, ValidationError

from backend.llm import ChatProvider, Message, ProviderError, ToolCall, ToolDefinition, ToolRequest
from backend.models import Role


class NoArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class FindPacks(NoArgs):
    purpose: Literal["availability", "book"]


class FarmerOrders(NoArgs):
    purpose: Literal["bookings", "cancel"]


class StockView(NoArgs):
    view: Literal["inventory", "low_stock"]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    schema: type[NoArgs]
    intent: str | None = None

    def definition(self) -> ToolDefinition:
        return ToolDefinition(name=self.name, description=self.description,
                              parameters=self.schema.model_json_schema())


KISAN = (
    Tool("farm_profile", "Read my farm profile including मेरी फसल (my crop), land and village.", NoArgs, "profile"),
    Tool("find_fertilizer", "Find fertilizer, shops or prices (availability), or preview a new reservation (book).", FindPacks),
    Tool("farmer_bookings", "Check my orders, status or pickup (bookings), or review cancellation (cancel).", FarmerOrders),
    Tool("farmer_help", "Explain farmer options for unrelated or unclear requests.", NoArgs, "help"),
)
VYAPARI = (
    Tool("shop_stock", "Check stock, prices or adjustments (inventory), or shortages and alerts (low_stock).", StockView),
    Tool("shop_bookings", "Review retailer orders, pending requests, acceptance, readiness or pickup.", NoArgs, "bookings"),
    Tool("shop_sales", "Review sales, revenue, bags sold or how to record a sale.", NoArgs, "sales"),
    Tool("shop_help", "Explain retailer options for unrelated or unclear requests.", NoArgs, "help"),
)
REGISTRY = {Role.kisan: KISAN, Role.vyapari: VYAPARI}


GUIDANCE = {
    Role.kisan: (
        "For a farmer, use farm_profile with no arguments for farm details, crop (फसल) or land. "
        "Use find_fertilizer with purpose=availability for finding stock or "
        "purpose=book to book new bags. For an existing order use farmer_bookings with "
        "purpose=bookings for status/history/pickup or purpose=cancel for cancellation."
    ),
    Role.vyapari: (
        "For a retailer, use shop_stock with view=inventory for normal stock questions "
        "including स्टॉक कितना. Use view=low_stock only for shortages or alerts. "
        "बिक्री means sales."
    ),
}


async def propose(provider: ChatProvider, role: Role, words: list[str]) -> ToolCall:
    return await provider.tool_call(ToolRequest(
        messages=(
            Message(role="system", content=(
                "Choose exactly one read-only function for these Indian agricultural commerce "
                "topic words. Use only its defined arguments. Use the help function if unclear. "
                "Do not answer in text. " + GUIDANCE[role]
            )),
            Message(role="user", content=" ".join(words)),
        ),
        tools=tuple(spec.definition() for spec in REGISTRY[role]),
        temperature=0, max_tokens=512,
    ))


Result = TypeVar("Result")


def execute(role: Role, call: ToolCall, handlers: dict[str, Callable[[str], Result]]) -> Result:
    """Validate independently of the provider before invoking a bound, local function."""
    spec = next((tool for tool in REGISTRY[role] if tool.name == call.name), None)
    if spec is None or spec.name not in handlers:
        raise ProviderError("invalid_response")
    try:
        arguments = spec.schema.model_validate(call.arguments)
    except ValidationError:
        raise ProviderError("invalid_response") from None

    def run(**kwargs: str) -> Result:
        intent = spec.intent or kwargs.get("purpose") or kwargs["view"]
        return handlers[spec.name](intent)

    tool = StructuredTool.from_function(run, name=spec.name, description=spec.description,
                                        args_schema=spec.schema)
    return tool.invoke(arguments.model_dump())
