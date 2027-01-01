"""One read-only farmer turn. Authorization and data stay outside the model."""

import re
from dataclasses import dataclass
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

from backend.agents.kisan_intent import (
    NEAR, Intent, asks_to_speak, topic_words,
)
from backend.agents.language import ADVICE, Style, product_terms, style
from backend.agents.tools import execute, propose
from backend.auth import Identity
from backend.bookings import ACTIVE, history
from backend.database import engine
from backend.inventory import Listing
from backend.inventory import listings as shared_listings
from backend.llm import ToolCall, get_provider
from backend.models import Role
from backend.profiles import FarmDetails, Text, read_profile


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    message: Text = Field(max_length=500, repr=False)
    product: Text | None = Field(default=None, max_length=80)
    pin_code: str | None = Field(default=None, pattern=r"^[1-9][0-9]{5}$")


class Order(BaseModel):
    id: UUID
    name: str
    shop_name: str
    bags: int
    status: str
    total_inr: Decimal | None


class Answer(BaseModel):
    intent: Intent
    reply: str
    listings: list[Listing] = Field(default_factory=list)
    bookings: list[Order] = Field(default_factory=list)


@dataclass(frozen=True)
class Context:
    user: Identity
    question: Question
    language: Style

    def say(self, hindi: str, bhojpuri: str, hinglish: str) -> str:
        return {"hindi": hindi, "bhojpuri": bhojpuri, "hinglish": hinglish}[self.language]


class State(TypedDict, total=False):
    words: list[str]
    intent: Intent
    call: ToolCall
    answer: Answer


async def route(state: State, runtime: Runtime[Context]) -> State:
    words = state["words"]
    if not words or ADVICE.intersection(words) or asks_to_speak(runtime.context.question.message, words):
        return {"intent": "help"}
    return {"call": await propose(get_provider(), runtime.context.user.role, words)}


def farm(state: State, runtime: Runtime[Context]) -> State:
    ctx = runtime.context
    profile = read_profile(ctx.user, FarmDetails, ctx.user.id)
    if not profile:
        text = ctx.say("पहले My profile में खेत की जानकारी भरें।",
                       "पहिले My profile में खेत के जानकारी भरीं।",
                       "Pehle My profile mein khet ki details bhariye.")
    else:
        details = profile.details
        text = ctx.say("आपकी मुख्य फसल", "रउआ के मुख्य फसल", "Aapki main crop")
        text += f" — {details.main_crop} · {details.village}, {details.district}"
        if details.area_acres is not None:
            text += f" · {details.area_acres} acres"
    return {"answer": Answer(intent="profile", reply=text)}


def availability(state: State, runtime: Runtime[Context]) -> State:
    ctx = runtime.context
    question = ctx.question
    words = set(state["words"])
    pin = question.pin_code
    if not pin:
        match = re.search(r"\b[1-9][0-9]{5}\b", question.message)
        if match:
            pin = match.group()
        elif words & NEAR:
            profile = read_profile(ctx.user, FarmDetails, ctx.user.id)
            if not profile:
                return {"answer": Answer(intent=state["intent"], reply=ctx.say(
                    "आपके इलाके का PIN क्या है?", "रउआ इलाका के PIN का बा?",
                    "Aapke area ka PIN kya hai?"))}
            pin = profile.details.pin_code
    aliases = product_terms(question.product, words)
    with Session(engine) as db:
        items = [item for item in shared_listings(db)
                 if (not pin or pin == item.pin_code)
                 and (not aliases or any(a in item.name.casefold() for a in aliases))]
    if not items:
        text = ctx.say("इस खोज में कोई उपलब्ध पैक नहीं मिला।",
                       "एह खोज में कवनो पैक ना मिलल।", "Is search mein koi pack nahi mila.")
    else:
        first = items[0]
        text = ctx.say("ये पैक मिले", "ई पैक मिलल", "Ye packs mile")
        text += f" ({len(items)}) · {first.name} {first.bag_kg} kg · {first.shop_name} · {first.bags} bags"
        if first.price_inr is not None:
            text += f" · ₹{first.price_inr}/bag"
        if state["intent"] == "book":
            text += ctx.say("। Find fertilizer में मात्रा चुनकर पुष्टि करें।",
                            "। Find fertilizer में मात्रा चुन के confirm करीं।",
                            ". Find fertilizer mein quantity chun kar confirm karein.")
    return {"answer": Answer(intent=state["intent"], reply=text, listings=items[:5])}


def orders(state: State, runtime: Runtime[Context]) -> State:
    ctx = runtime.context
    cancel = state["intent"] == "cancel"
    with Session(engine) as db:
        rows = [Order.model_validate(row, from_attributes=True) for row in history(db, ctx.user)
                if not cancel or row.status in ACTIVE]
    if not rows:
        text = ctx.say("कोई ऐसी बुकिंग नहीं मिली।", "अइसन बुकिंग ना मिलल।",
                       "Aisi koi booking nahi mili.")
    elif cancel:
        text = ctx.say("Bookings में सही बुकिंग चुनकर रद्द करने की पुष्टि करें।",
                       "Bookings में सही बुकिंग चुन के रद्द करे के पुष्टि करीं।",
                       "Bookings mein sahi booking chun kar cancellation confirm karein.")
    else:
        first = rows[0]
        text = ctx.say("आपकी आखिरी बुकिंग", "रउआ के पिछला बुकिंग", "Aapki latest booking")
        text += f" · {first.name} · {first.shop_name} · {first.bags} bags · {first.status}"
        if any(row.status == "ready" for row in rows):
            text += ctx.say("। पिकअप की जानकारी Bookings में देखें।",
                            "। पिकअप के जानकारी Bookings में देखीं।",
                            ". Pickup details Bookings mein dekhein.")
    return {"answer": Answer(intent=state["intent"], reply=text, bookings=rows[:5])}


def help_farmer(state: State, runtime: Runtime[Context]) -> State:
    if asks_to_speak(runtime.context.question.message, state["words"]):
        return {"answer": Answer(intent="help", reply=runtime.context.say(
            "जी, मैं उर्वी हूँ। बताइए, क्या पूछना है?",
            "जी, हम उर्वी हईं। बताईं, का पूछे के बा?",
            "Ji, main Urvi hoon. Bataiye, kya poochhna hai?"))}
    if ADVICE.intersection(state["words"]):
        return {"answer": Answer(intent="help", reply=runtime.context.say(
            "मेरे पास सही मात्रा की पक्की जानकारी नहीं है। कृषि विशेषज्ञ से पूछें।",
            "सही मात्रा के पक्का जानकारी नइखे। कृषि विशेषज्ञ से पूछीं।",
            "Mere paas verified dose ki jaankari nahi hai. Krishi expert se poochhein."))}
    return {"answer": Answer(intent="help", reply=runtime.context.say(
        "मैं उर्वी हूँ। खाद ढूँढने, बुकिंग देखने या खेत की जानकारी में मदद कर सकती हूँ।",
        "हम उर्वी हईं। खाद खोजीं कि रउआ के बुकिंग देखाईं?",
        "Main Urvi hoon. Khaad dhoondhun ya aapki booking ya farm profile dikhaun?"))}


def dispatch(state: State, runtime: Runtime[Context]) -> State:
    return execute(runtime.context.user.role, state["call"], {
        "farm_profile": lambda intent: farm({**state, "intent": intent}, runtime),
        "find_fertilizer": lambda intent: availability({**state, "intent": intent}, runtime),
        "farmer_bookings": lambda intent: orders({**state, "intent": intent}, runtime),
        "farmer_help": lambda intent: help_farmer({**state, "intent": intent}, runtime),
    })


def build_graph() -> CompiledStateGraph:
    graph = StateGraph(State, context_schema=Context)
    graph.add_node("propose", route)
    graph.add_node("execute", dispatch)
    graph.add_node("help", help_farmer)
    graph.add_edge(START, "propose")
    graph.add_conditional_edges("propose", lambda state: "execute" if "call" in state else "help",
                                ["execute", "help"])
    graph.add_edge("execute", END)
    graph.add_edge("help", END)
    return graph.compile()


_graph = build_graph()


async def ask(user: Identity, question: Question) -> Answer:
    if user.role != Role.kisan:
        raise HTTPException(403, "Access denied")
    words = topic_words(question.message)
    context = Context(user, question, style(question.message, words))
    with tracing_context(enabled=False):
        result = await _graph.ainvoke({"words": words}, context=context)
    return result["answer"]
