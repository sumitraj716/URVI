"""URVI HTTP API."""

from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from backend.database import database_ready

app = FastAPI(title="URVI API")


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
