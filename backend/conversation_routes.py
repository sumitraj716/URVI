"""Opt-in continuations. Existing single-question endpoints remain read-only."""

from fastapi import APIRouter, Depends, HTTPException, Request

from backend.agents.conversation import Decision, Response, Turn, respond
from backend.auth import Identity, digest
from backend.auth_routes import COOKIE, guard_write
from backend.inventory_routes import Owner
from backend.llm import ProviderError
from backend.profiles import ExpectedAccount, Farmer

router = APIRouter(prefix="/api", tags=["Conversation"], dependencies=[Depends(guard_write)])


async def handle(request: Request, user: Identity, turn: Turn | Decision) -> Response:
    try:
        return await respond(user, digest(request.cookies[COOKIE]), turn)
    except ProviderError:
        raise HTTPException(503, "Assistant unavailable. Please try again.") from None


@router.post("/kisan/agent/turn", response_model_exclude_none=True)
async def farmer_turn(request: Request, user: Farmer, expected: ExpectedAccount,
                      turn: Turn | Decision) -> Response:
    if expected != user.id:
        raise HTTPException(403, "Account changed")
    return await handle(request, user, turn)


@router.post("/vyapari/agent/turn", response_model_exclude_none=True)
async def shop_turn(request: Request, user: Owner, turn: Turn | Decision) -> Response:
    return await handle(request, user, turn)
