"""Shop-scoped, read-only LangGraph workflow for a single retailer question."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import TypedDict
from uuid import UUID

from fastapi import HTTPException
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langsmith import tracing_context
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from backend.agents.language import ADVICE, Style, product_terms, style
from backend.agents.vyapari_intent import (
    STATUSES, Intent, Status, reporting_period, topic_words, unsupported_period,
)
from backend.agents.tools import execute, propose
from backend.auth import Identity
from backend.bookings import history
from backend.database import engine
from backend.inventory import Item, shop_inventory
from backend.llm import ToolCall, get_provider
from backend.models import Role
from backend.profiles import Text
from backend.sales import Period, period_bounds, sales_summary


class ShopQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    message: Text = Field(max_length=500, repr=False)
    product: Text | None = Field(default=None, max_length=80)
    period: Period | None = None
    status: Status | None = None


class ShopOrder(BaseModel):
    id: UUID
    name: str
    bag_kg: Decimal
    bags: int
    status: Status
    created_at: datetime


class ShopAnswer(BaseModel):
    intent: Intent
    reply: str
    count: int = 0
    period: Period | None = None
    status: Status | None = None
    bags: int | None = None
    reserved: int | None = None
    total_inr: Decimal | None = None
    inventory: list[Item] = Field(default_factory=list)
    bookings: list[ShopOrder] = Field(default_factory=list)


@dataclass(frozen=True)
class Context:
    user: Identity
    language: Style
    products: list[str]
    period: Period | None
    status: Status | None

    def matches(self, name: str) -> bool:
        return not self.products or any(term in name.casefold() for term in self.products)

    def say(self, hindi: str, bhojpuri: str, hinglish: str) -> str:
        return {"hindi": hindi, "bhojpuri": bhojpuri, "hinglish": hinglish}[self.language]


class State(TypedDict, total=False):
    words: list[str]
    intent: Intent
    call: ToolCall
    answer: ShopAnswer


async def route(state: State, runtime: Runtime[Context]) -> State:
    words = state["words"]
    if not words or ADVICE.intersection(words):
        return {"intent": "help"}
    return {"call": await propose(get_provider(), runtime.context.user.role, words)}


def stock(state: State, runtime: Runtime[Context]) -> State:
    ctx = runtime.context
    low = state["intent"] == "low_stock"
    with Session(engine) as db:
        items = [row for row in shop_inventory(db, ctx.user)
                 if not row.archived and (not low or row.low_stock) and ctx.matches(row.name)]
    bags = sum(row.bags for row in items)
    reserved = sum(row.reserved for row in items)
    title = ctx.say("कम स्टॉक", "कम स्टॉक", "Low stock") if low else "Inventory"
    balance = ctx.say(f"{bags} बोरी उपलब्ध हैं, {reserved} बुक हैं।",
                      f"{bags} बोरी बाकी बा, {reserved} बुक बा।",
                      f"{bags} bags available hain, {reserved} reserved hain.")
    text = f"{title} · {len(items)} packs · {balance}"
    if items:
        first = items[0]
        text += f" {first.name} {first.bag_kg} kg · {first.bags} bags."
    text += ctx.say(" बदलाव Inventory में जाँचकर करें।", " बदलाव Inventory में जाँच के करीं।",
                    " Changes Inventory mein review karein.")
    return {"answer": ShopAnswer(intent=state["intent"], reply=text, count=len(items),
                                 bags=bags, reserved=reserved, inventory=items[:5])}


def orders(state: State, runtime: Runtime[Context]) -> State:
    ctx = runtime.context
    period = ctx.period or "all"
    bounds = period_bounds(period)
    with Session(engine) as db:
        rows = [ShopOrder.model_validate(row, from_attributes=True)
                for row in history(db, ctx.user)
                if ctx.matches(row.name) and (not ctx.status or row.status == ctx.status)
                and (bounds is None or bounds[0] <= row.created_at < bounds[1])]
    label = ctx.status or "all"
    text = ctx.say(f"{len(rows)} बुकिंग मिलीं।", f"{len(rows)} बुकिंग मिलल।",
                   f"{len(rows)} bookings mili hain.") + f" ({period} · {label})"
    if rows:
        first = rows[0]
        text += f" #{str(first.id)[:8]} · {first.name} · {first.bags} bags · {first.status}."
        text += ctx.say(" बदलाव के लिए Bookings में पुष्टि करें।",
                        " बदलाव खातिर Bookings में पुष्टि करीं।",
                        " Changes Bookings mein confirm karein.")
    return {"answer": ShopAnswer(intent="bookings", reply=text, count=len(rows),
                                 status=ctx.status, period=period, bookings=rows[:5])}


def sales(state: State, runtime: Runtime[Context]) -> State:
    ctx = runtime.context
    period = ctx.period or "today"
    with Session(engine) as db:
        report = sales_summary(db, ctx.user, period, ctx.matches)
    count = len(report.sales)
    amount = f"₹{report.total_inr:.2f}"
    text = ctx.say(f"{report.bags} बोरी की कुल बिक्री {amount} हुई।",
                   f"{report.bags} बोरी के कुल बिक्री {amount} भइल।",
                   f"{report.bags} bags ki gross sales {amount} hui.")
    text += f" ({period} IST · {count} transactions)"
    text += ctx.say(" नई बिक्री Sales में दर्ज करें।", " नया बिक्री Sales में दर्ज करीं।",
                    " Nayi sale Sales mein record karein.")
    return {"answer": ShopAnswer(intent="sales", reply=text, period=period,
                                 count=count, bags=report.bags, total_inr=report.total_inr)}


def help_shop(state: State, runtime: Runtime[Context]) -> State:
    return {"answer": ShopAnswer(intent="help", reply=runtime.context.say(
        "मैं उर्वी हूँ। स्टॉक, बुकिंग या बिक्री में क्या देखना चाहेंगे?",
        "हम उर्वी हईं। स्टॉक, बुकिंग कि बिक्री देखाईं?",
        "Main Urvi hoon. Stock, bookings ya sales mein kya dikhaun?"))}


def dispatch(state: State, runtime: Runtime[Context]) -> State:
    return execute(runtime.context.user.role, state["call"], {
        "shop_stock": lambda intent: stock({**state, "intent": intent}, runtime),
        "shop_bookings": lambda intent: orders({**state, "intent": intent}, runtime),
        "shop_sales": lambda intent: sales({**state, "intent": intent}, runtime),
        "shop_help": lambda intent: help_shop({**state, "intent": intent}, runtime),
    })


def build_graph() -> CompiledStateGraph:
    graph = StateGraph(State, context_schema=Context)
    graph.add_node("propose", route)
    graph.add_node("execute", dispatch)
    graph.add_node("help", help_shop)
    graph.add_edge(START, "propose")
    graph.add_conditional_edges("propose", lambda state: "execute" if "call" in state else "help",
                                ["execute", "help"])
    graph.add_edge("execute", END)
    graph.add_edge("help", END)
    return graph.compile()


_graph = build_graph()


async def ask(user: Identity, question: ShopQuestion) -> ShopAnswer:
    if user.role != Role.vyapari:
        raise HTTPException(403, "Access denied")
    words = topic_words(question.message)
    status = question.status or next(
        (key for key, terms in STATUSES.items() if terms.intersection(words)), None
    )
    context = Context(user, style(question.message, words), product_terms(question.product, set(words)),
                      question.period or reporting_period(question.message), status)
    if context.period is None and unsupported_period(question.message):
        return ShopAnswer(intent="help", reply=context.say(
            "आज, पिछले 7 दिन, पिछले 30 दिन या अब तक का हिसाब दिखाऊँ?",
            "आज के, पिछला 7 दिन के, 30 दिन के कि अब तक के हिसाब देखाईं?",
            "Aaj, pichhle 7 din, 30 din ya ab tak ka hisaab dikhaun?"))
    with tracing_context(enabled=False):
        result = await _graph.ainvoke({"words": words}, context=context)
    return result["answer"]
