"""Inventory HTTP boundary. No client-supplied retailer selectors."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import Identity
from backend.auth_routes import guard_write, require_role
from backend.database import engine
from backend.inventory import (
    Adjustment, Event, Item, Lifecycle, Listing, NewItem, Settings,
    create_item, edit_item, listings, owned_item, snapshot,
)
from backend.models import RetailerProfile, Role, StockEvent, StockItem

router = APIRouter(prefix="/api", tags=["Inventory"])


def retailer(
    user: Annotated[Identity, Depends(require_role(Role.vyapari))],
    x_urvi_account: Annotated[UUID, Header()],
) -> Identity:
    if x_urvi_account != user.id:
        raise HTTPException(403, "Account changed")
    return user


Owner = Annotated[Identity, Depends(retailer)]
StockChange = Annotated[Adjustment | Settings | Lifecycle, Body(discriminator="action")]


@router.get("/vyapari/inventory")
def inventory(user: Owner) -> list[Item]:
    with Session(engine) as db:
        profile = db.get(RetailerProfile, user.id)
        rows = db.scalars(select(StockItem).filter_by(owner_id=user.id).order_by(
            StockItem.name_key, StockItem.bag_kg
        ))
        return [snapshot(row, profile) for row in rows]


@router.post("/vyapari/inventory", status_code=201, dependencies=[Depends(guard_write)])
def add(user: Owner, data: NewItem) -> Item:
    with Session(engine) as db, db.begin():
        return create_item(db, user, data)


@router.patch("/vyapari/inventory/{item_id}", dependencies=[Depends(guard_write)])
def change(user: Owner, item_id: UUID, data: StockChange) -> Item:
    with Session(engine) as db, db.begin():
        return edit_item(db, user, item_id, data)


@router.get("/vyapari/inventory/{item_id}/history")
def history(user: Owner, item_id: UUID) -> list[Event]:
    with Session(engine) as db:
        row = owned_item(db, user.id, item_id)
        events = db.scalars(select(StockEvent).filter_by(item_id=row.id).order_by(
            StockEvent.version.desc()
        ))
        return [Event.model_validate(event) for event in events]


@router.get("/kisan/availability", dependencies=[Depends(require_role(Role.kisan))])
def availability() -> list[Listing]:
    with Session(engine) as db:
        return listings(db)
