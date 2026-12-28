"""Session-bound booking requests, status changes and history."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from backend.auth import Identity
from backend.auth_routes import current_identity, guard_write
from backend.bookings import (
    Collect, Decision, Ready, Receipt, RequestBooking, history, reserve, transition,
)
from backend.database import engine

router = APIRouter(prefix="/api/bookings", tags=["Bookings"])


def participant(
    user: Annotated[Identity, Depends(current_identity)],
    x_urvi_account: Annotated[UUID, Header()],
) -> Identity:
    if x_urvi_account != user.id:
        raise HTTPException(403, "Account changed")
    return user


Actor = Annotated[Identity, Depends(participant)]
Change = Annotated[Decision | Ready | Collect, Body(discriminator="action")]


@router.get("", response_model_exclude_none=True)
def bookings(user: Actor) -> list[Receipt]:
    with Session(engine) as db:
        return history(db, user)


@router.post("", status_code=201, dependencies=[Depends(guard_write)], response_model_exclude_none=True)
def create(user: Actor, data: RequestBooking) -> Receipt:
    with Session(engine) as db, db.begin():
        return reserve(db, user, data)


@router.patch("/{booking_id}", dependencies=[Depends(guard_write)], response_model_exclude_none=True)
def update(user: Actor, booking_id: UUID, data: Change) -> Receipt:
    with Session(engine) as db, db.begin():
        return transition(db, user, booking_id, data)
