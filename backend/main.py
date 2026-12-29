"""URVI HTTP API."""

from collections.abc import Awaitable, Callable
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from pydantic import BaseModel

from backend.auth_routes import router
from backend.booking_routes import router as booking_router
from backend.database import database_ready
from backend.profiles import router as profile_router
from backend.inventory_routes import router as inventory_router
from backend.speech import SpeechError, SpeechUnavailable
from backend.speech_routes import router as speech_router
from backend.voice_routes import router as voice_router
from backend.sales_routes import router as sales_router
from backend.kisan_routes import router as kisan_router
from backend.vyapari_routes import router as vyapari_router
from backend.conversation_routes import router as conversation_router

app = FastAPI(title="URVI API")
app.include_router(router)
app.include_router(speech_router)
app.include_router(voice_router)
app.include_router(booking_router)
app.include_router(profile_router)
app.include_router(inventory_router)
app.include_router(sales_router)
app.include_router(kisan_router)
app.include_router(vyapari_router)
app.include_router(conversation_router)


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError) -> JSONResponse:
    # FastAPI's default errors can contain the submitted password or raw body.
    return JSONResponse(status_code=422, content={"detail": "Invalid request data"})


@app.exception_handler(SQLAlchemyError)
async def database_unavailable(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


@app.middleware("http")
async def prevent_caching(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


class Health(BaseModel):
    service: Literal["urvi-api"]
    status: Literal["ok"]


@app.get("/api/health")
async def health() -> Health:
    """Report process liveness without contacting external services."""
    return Health(service="urvi-api", status="ok")


@app.get("/api/ready", responses={503: {"description": "Database unavailable or behind"}})
def readiness() -> Health:
    """Report database readiness separately from process liveness."""
    if not database_ready():
        raise HTTPException(status_code=503, detail="Database not ready")
    return Health(service="urvi-api", status="ok")


@app.exception_handler(SpeechError)
async def speech_failure(request: Request, exc: SpeechError) -> JSONResponse:
    status = 503 if isinstance(exc, SpeechUnavailable) else 502
    return JSONResponse(status_code=status, content={"detail": "Speech conversion failed"})
