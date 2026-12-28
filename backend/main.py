"""URVI HTTP API."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="URVI API")


class Health(BaseModel):
    service: Literal["urvi-api"]
    status: Literal["ok"]


@app.get("/api/health")
async def health() -> Health:
    """Report process liveness without contacting external services."""
    return Health(service="urvi-api", status="ok")
