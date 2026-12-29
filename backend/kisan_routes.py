"""Authenticated, stateless Kisan assistant."""

from fastapi import APIRouter, Depends, HTTPException

from backend.agents.kisan import Answer, Question, ask
from backend.auth_routes import guard_write
from backend.llm import ProviderError
from backend.profiles import ExpectedAccount, Farmer

router = APIRouter(prefix="/api/kisan", tags=["Kisan Agent"])


@router.post("/agent", dependencies=[Depends(guard_write)])
async def kisan_agent(user: Farmer, expected: ExpectedAccount, question: Question) -> Answer:
    if user.id != expected:
        raise HTTPException(403, "Account changed")
    try:
        return await ask(user, question)
    except ProviderError:
        raise HTTPException(503, "Assistant unavailable. Please try again.") from None
