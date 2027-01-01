"""Short-lived, session-scoped continuations for both LangGraph assistants."""

import re
from datetime import UTC, datetime, timedelta
from typing import Literal, Self, TypedDict
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langsmith import tracing_context
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.agents import dialogue, kisan, kisan_intent, vyapari, vyapari_intent
from backend.agents.actions import (
    STOCK, Action, Fields, Outcome, Preview, Review, apply_review, authorize, preview,
)
from backend.agents.language import PRODUCTS, Style, bag_counts, style
from backend.auth import Identity
from backend.database import engine
from backend.inventory import MAX_BAGS
from backend.models import Account, Conversation, LoginSession, Role
from backend.profiles import Text
from backend.sales import Period

IDLE = timedelta(minutes=15)
REVIEW = timedelta(minutes=5)


class Turn(Fields):
    turn_id: UUID | None = None
    message: Text | None = Field(default=None, max_length=500, repr=False)
    period: Period | None = None
    status: vyapari_intent.Status | None = None

    @model_validator(mode="after")
    def require_content(self) -> Self:
        if not self.model_dump(exclude_none=True, exclude={"turn_id"}):
            raise ValueError("Empty turn")
        for value in (self.message, self.product, self.instructions, self.reason):
            if value and re.search(r"(?<![0-9a-zA-Z])[A-Fa-f0-9]{12}(?![0-9a-zA-Z])", value):
                raise ValueError("Use the signed-in pickup screen for codes")
        return self


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    turn_id: UUID
    decision: Literal["confirm", "discard"]


class Memory(BaseModel):
    fields: Fields = Field(default_factory=Fields)
    topic: str | None = None
    period: Period | None = None
    status: vyapari_intent.Status | None = None
    language: Style = "hinglish"
    review: Review | None = None


class Response(BaseModel):
    stage: Literal["answer", "clarify", "review", "completed", "discarded"]
    reply: str
    turn_id: UUID | None = None
    expires_at: datetime | None = None
    answer: kisan.Answer | vyapari.ShopAnswer | None = None
    draft: Preview | None = None
    outcome: Outcome | None = None


def current(db: Session, user: Identity, key: bytes, turn_id: UUID | None,
            *, lock: bool) -> Conversation | None:
    query = select(LoginSession).join(Account).where(
        LoginSession.token_digest == key, LoginSession.account_id == user.id,
        LoginSession.expires_at > func.now(), Account.active, Account.role == user.role,
    )
    if lock:
        query = query.with_for_update(of=LoginSession)
    if not db.scalar(query):
        raise HTTPException(401, "Sign in required")
    row = db.get(Conversation, key, with_for_update=lock)
    if turn_id is not None:
        if not row or row.turn_id != turn_id or row.role != user.role:
            raise HTTPException(409, "Turn unavailable. Start a new conversation.")
        if row.expires_at <= datetime.now(UTC):
            raise HTTPException(409, "Turn expired. Start a new conversation.")
    return row


def load(user: Identity, key: bytes, turn_id: UUID | None) -> Memory:
    with Session(engine) as db:
        row = current(db, user, key, turn_id, lock=False)
        if not turn_id:
            return Memory()
        state = Memory.model_validate(row.state)
        if state.review:
            raise HTTPException(409, "Confirm or discard the review first.")
        return state


def save(user: Identity, key: bytes, turn_id: UUID | None, state: Memory, reply: Response) -> Response:
    with Session(engine) as db, db.begin():
        row = current(db, user, key, turn_id, lock=True)
        if row is None:
            row = Conversation(session_digest=key)
            db.add(row)
        row.role = user.role.value
        row.turn_id = reply.turn_id = uuid4()
        row.expires_at = reply.expires_at = datetime.now(UTC) + (REVIEW if state.review else IDLE)
        row.state = state.model_dump(mode="json", exclude_none=True)
        db.flush()
        db.execute(delete(Conversation).where(Conversation.expires_at <= func.now()))
    return reply


def decide(user: Identity, key: bytes, request: Decision) -> Response:
    conflict = None
    with Session(engine) as db, db.begin():
        row = current(db, user, key, request.turn_id, lock=True)
        state = Memory.model_validate(row.state)
        if request.decision == "discard":
            db.delete(row)
            return Response(stage="discarded", reply="ठीक है, मैंने कोई बदलाव नहीं किया।")
        if state.review is None:
            raise HTTPException(409, "Review an action before confirming.")
        try:
            # A stale command rolls back while consumption of this review still commits.
            with db.begin_nested():
                outcome = apply_review(db, user, state.review)
        except HTTPException as error:
            conflict = error
        db.delete(row)
    if conflict:
        raise conflict
    return Response(stage="completed", outcome=outcome,
                    reply=f"{outcome.action} · {outcome.status} · #{str(outcome.id)[:8]}")


TRIGGERS: dict[Action, set[str]] = {
    "book": {"book", "reserve", "बुक"}, "cancel": {"cancel", "रद्द", "कैंसिल"},
    "accept": {"accept", "मंजूर"}, "reject": {"reject"},
    "receive": {"receive", "add stock", "जोड़ो"}, "remove": {"remove", "घटाओ"},
    "sale": {"sell", "record sale", "record a sale", "walk in sale", "बेचो"}, "ready": {"mark ready", "तैयार करो"},
}


def requested_action(text: str) -> Action | None:
    tokens = re.findall(r"[a-z0-9_\u0900-\u0963\u0966-\u097f]+", text.lower())
    phrases = set(tokens) | {" ".join(tokens[i:i+n]) for i in range(len(tokens)) for n in (2, 3)}
    choices = [action for action, triggers in TRIGGERS.items() if triggers & phrases]
    if len(choices) > 1:
        raise HTTPException(422, "Choose one action")
    return choices[0] if choices else None


def details(state: Memory, turn: Turn, user: Identity) -> None:
    """Update only validated slots. Free text cannot confirm a review."""
    text = turn.message or ""
    farmer = user.role == Role.kisan
    if (farmer and (turn.status or turn.period)) or (not farmer and turn.pin_code):
        raise HTTPException(422, "Unsupported filter")
    words = (kisan_intent if farmer else vyapari_intent).topic_words(text)
    if words:
        state.language = style(text, words)
    fields = state.fields
    action = turn.action or requested_action(text)
    if action:
        if fields.action and action != fields.action:
            raise HTTPException(409, "Discard the previous action first.")
        authorize(user, action)
        fields.action = action
    if fields.action and (turn.period or turn.status):
        raise HTTPException(422, "Report filters cannot select an action")
    for name, value in turn.model_dump(include=set(Fields.model_fields), exclude_none=True).items():
        setattr(fields, name, value)
    if not turn.product:
        products = [name for name, aliases in PRODUCTS.items() if set(aliases).intersection(words)]
        if len(products) == 1:
            fields.product = products[0]
    if farmer and not turn.pin_code:
        match = re.search(r"\b[1-9][0-9]{5}\b", text)
        if match:
            fields.pin_code = match.group()
    if not farmer:
        period = turn.period or vyapari_intent.reporting_period(text)
        if period or vyapari_intent.unsupported_period(text):
            state.period = period
        state.status = turn.status or next(
            (key for key, terms in vyapari_intent.STATUSES.items() if terms.intersection(words)),
            state.status,
        )
    follow_up = farmer and not fields.action and state.topic in ("availability", "book")
    if follow_up and turn.bags:
        fields.action = "book"
    if (follow_up or fields.action in STOCK) and turn.bags is None:
        try:
            amounts = bag_counts(text, follow_up=follow_up)
        except ValueError:
            raise HTTPException(422, "Specify one bag count") from None
        if len(amounts) > 1:
            raise HTTPException(422, "Specify one bag count")
        if amounts:
            if follow_up:
                fields.action = "book"
            fields.bags = amounts[0]
    if fields.bags is not None and not 1 <= fields.bags <= MAX_BAGS:
        raise HTTPException(422, "Invalid bag count")
    if fields.action is None and any((fields.bags, fields.target_id, fields.price_inr,
                                      fields.reason, fields.instructions)):
        raise HTTPException(422, "Specify an action")


def prepare(user: Identity, state: Memory) -> Response:
    with Session(engine) as db:
        draft = preview(db, user, state.fields)
    state.review = draft.review
    if draft.review:
        review = draft.review
        amount = f" · ₹{review.total_inr:.2f}" if review.total_inr is not None else ""
        prompt = {"hindi": "विवरण जाँचकर पुष्टि करें या छोड़ दें।",
                  "bhojpuri": "ब्योरा जाँच के पुष्टि करीं या छोड़ दीं।",
                  "hinglish": "Details check karke confirm ya discard karein."}[state.language]
        item = review.target
        parts = [review.action, f"{item.name} {item.bag_kg} kg", f"{review.bags} bags"]
        if item.shop_name:
            parts.append(f"{item.shop_name}, {item.district} {item.pin_code}")
        if item.status:
            parts.append(f"#{str(item.id)[:8]} ({item.status})")
        if review.price_inr is not None:
            parts.append(f"₹{review.price_inr}/bag{amount}")
        elif review.action == "book":
            parts.append("Price not listed")
        if review.available_after is not None:
            parts.append(f"{review.available_after} bags left")
        if review.instructions or review.reason:
            parts.append(review.instructions or review.reason)
        return Response(stage="review", reply=" · ".join(parts) + ". " + prompt, draft=draft)
    if not draft.choices:
        text = {
            "hindi": "मुझे ऐसा कोई रिकॉर्ड नहीं मिला। कुछ और ढूँढूँ?",
            "bhojpuri": "अइसन कवनो रिकॉर्ड ना मिलल। कुछ अउरी खोजीं?",
            "hinglish": "Mujhe aisa koi record nahi mila. Kuch aur dhoondhun?",
        }[state.language]
    else:
        prompts = {
            "target_id": "Which pack or booking? Choose its ID.",
            "bags": "Kitni bori?", "price_inr": "Ek bag ka price kitna hai?",
            "reason": "Stock change ka reason batayein.",
            "instructions": "Pickup instructions batayein.",
        }
        if state.language != "hinglish":
            prompts.update(target_id="कौन सा पैक या बुकिंग? उसका ID चुनें।",
                           bags="केतना बोरी चाहीं?" if state.language == "bhojpuri" else "कितनी बोरी?",
                           price_inr="एक बोरी का दाम कितना है?", reason="स्टॉक बदलने की वजह बताएं।",
                           instructions="पिकअप की जानकारी दें।")
        text = " ".join(prompts[name] for name in draft.missing)
    return Response(stage="clarify", reply=text, draft=draft)


async def read(user: Identity, state: Memory, turn: Turn) -> Response:
    fields = state.fields
    message = turn.message or ""
    # Supplement short follow-ups with a fixed topic, never a previous transcript.
    topics = {"sales": "sales", "bookings": "bookings", "low_stock": "low stock",
              "inventory": "inventory", "availability": "fertilizer", "profile": "farm profile",
              "book": "fertilizer", "cancel": "booking status"}
    words = (kisan_intent if user.role == Role.kisan else vyapari_intent).topic_words(message)
    voice_request = user.role == Role.kisan and kisan_intent.asks_to_speak(message, words)
    if not voice_request and state.topic in topics and not set(words).intersection({
        "stock", "inventory", "sales", "बिक्री", "booking", "bookings", "बुकिंग", "profile", "फसल",
    }):
        message = f"{topics[state.topic]} {message}"[:500]
    if not message.strip():
        raise HTTPException(422, "Ask a question or choose an action")
    if user.role == Role.kisan:
        answer = await kisan.ask(user, kisan.Question(message=message, product=fields.product,
                                                     pin_code=fields.pin_code))
    else:
        answer = await vyapari.ask(user, vyapari.ShopQuestion(
            message=message, product=fields.product, period=state.period, status=state.status))
    state.topic = answer.intent
    return Response(stage="answer", answer=answer, reply=answer.reply)


class GraphState(TypedDict, total=False):
    memory: Memory
    turn: Turn
    response: Response
    history: dialogue.History


def merge(state: GraphState, runtime: Runtime[Identity]) -> GraphState:
    memory = state["memory"].model_copy(deep=True)
    details(memory, state["turn"], runtime.context)
    return {"memory": memory}


def draft_action(state: GraphState, runtime: Runtime[Identity]) -> GraphState:
    memory = state["memory"].model_copy(deep=True)
    return {"response": prepare(runtime.context, memory), "memory": memory}


async def answer_question(state: GraphState, runtime: Runtime[Identity]) -> GraphState:
    memory = state["memory"].model_copy(deep=True)
    answer = await read(runtime.context, memory, state["turn"])
    return {"response": answer, "memory": memory}


def route_turn(state: GraphState) -> str:
    memory, turn = state["memory"], state["turn"]
    if memory.fields.action:
        return "draft"
    if not turn.message or turn.model_dump(exclude_none=True, exclude={"message", "turn_id"}):
        return "answer"
    if dialogue.business(turn.message, memory.topic):
        return "answer"
    return "chat"


async def chat(state: GraphState, runtime: Runtime[Identity]) -> GraphState:
    text = state["turn"].message
    assert text
    user = runtime.context
    reply, history = await dialogue.reply(user.role, text, state.get("history", ()))
    model = kisan.Answer if user.role == Role.kisan else vyapari.ShopAnswer
    answer = model(intent="help", reply=reply)
    memory = Memory(topic="help", language=state["memory"].language)
    return {"memory": memory, "history": history,
            "response": Response(stage="answer", answer=answer, reply=reply)}


def build_graph() -> CompiledStateGraph:
    graph = StateGraph(GraphState, context_schema=Identity)
    graph.add_node("merge", merge)
    graph.add_node("draft", draft_action)
    graph.add_node("answer", answer_question)
    graph.add_node("chat", chat)
    graph.add_edge(START, "merge")
    graph.add_conditional_edges("merge", route_turn, ["draft", "answer", "chat"])
    graph.add_edge("chat", END)
    graph.add_edge("draft", END)
    graph.add_edge("answer", END)
    return graph.compile()


_graph = build_graph()


async def respond(user: Identity, key: bytes, turn: Turn | Decision) -> Response:
    # Confirmation bypasses inference. Session material never enters graph state.
    if isinstance(turn, Decision):
        response = await run_in_threadpool(decide, user, key, turn)
        dialogue.remember(key, None, (), 0)
        return response
    memory = await run_in_threadpool(load, user, key, turn.turn_id)
    history = dialogue.recall(key, turn.turn_id)
    with tracing_context(enabled=False):
        result = await _graph.ainvoke({"memory": memory, "turn": turn, "history": history}, context=user)
    response = await run_in_threadpool(save, user, key, turn.turn_id, result["memory"], result["response"])
    dialogue.remember(key, response.turn_id, result["history"], IDLE.total_seconds())
    return response
