"""Session-bound retailer assistant."""

from fastapi import APIRouter, Depends, HTTPException

from backend.agents.vyapari import ShopAnswer, ShopQuestion, ask
from backend.auth_routes import guard_write
from backend.inventory_routes import Owner
from backend.llm import ProviderError

router = APIRouter(prefix="/api/vyapari", tags=["Vyapari Agent"])


@router.post("/agent", dependencies=[Depends(guard_write)], response_model_exclude_none=True)
async def vyapari_agent(user: Owner, question: ShopQuestion) -> ShopAnswer:
    try:
        return await ask(user, question)
    except ProviderError:
        raise HTTPException(503, "Assistant unavailable. Please try again.") from None
