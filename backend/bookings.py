"""Booking rules and atomic changes to available and reserved stock."""

import secrets
from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, Field, StrictInt
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import Identity
from backend.inventory import MAX_BAGS, Command, Price, record
from backend.models import Account, Booking, BookingEvent, RetailerProfile, Role, StockItem
from backend.profiles import Text
from backend.sales import collection_sale

ACTIVE = ("pending", "accepted", "ready")


class RequestBooking(Command):
    item_id: UUID
    version: StrictInt = Field(gt=0)
    bags: StrictInt = Field(gt=0, le=MAX_BAGS)


class Decision(Command):
    action: Literal["accept", "reject", "cancel"]
    expected_status: Literal["pending", "accepted", "ready"]


class Ready(Command):
    action: Literal["ready"]
    expected_status: Literal["accepted"]
    instructions: Text = Field(max_length=240)


class Collect(Command):
    price_inr: Price | None = None
    action: Literal["collect"]
    expected_status: Literal["ready"]
    code: str = Field(pattern=r"^[A-Za-z0-9]{12}$")


class Receipt(BaseModel):
    id: UUID
    created_at: datetime
    status: str
    shop_name: str
    district: str
    pin_code: str
    name: str
    bag_kg: Decimal
    bags: int
    price_inr: Decimal | None
    total_inr: Decimal | None
    instructions: str | None
    pickup_code: str | None = None


def receipt(order: Booking, item: StockItem, user: Identity) -> Receipt:
    price = order.price_inr
    return Receipt(
        id=order.id, created_at=order.created_at, status=order.status,
        shop_name=order.shop_name, district=order.district, pin_code=order.pin_code,
        name=item.name, bag_kg=item.bag_kg, bags=order.bags, price_inr=price,
        total_inr=price * order.bags if price is not None else None,
        instructions=order.instructions if order.status == "ready" else None,
        pickup_code=order.pickup_code if user.role == Role.kisan and order.status == "ready" else None,
    )


def history(db: Session, user: Identity) -> list[Receipt]:
    scope = Booking.farmer_id == user.id if user.role == Role.kisan else StockItem.owner_id == user.id
    rows = db.execute(select(Booking, StockItem).join(StockItem).where(scope)
                      .order_by(Booking.created_at.desc()))
    return [receipt(order, item, user) for order, item in rows]


def check_actor(db: Session, user: Identity, command: Command) -> None:
    if not command.confirmed:
        raise HTTPException(422, "Confirmation required")
    actor = db.get(Account, user.id, with_for_update=True)
    if not actor or not actor.active or actor.role != user.role:
        raise HTTPException(403, "Account changed")


def log_status(db: Session, order: Booking, user: Identity) -> None:
    db.flush()
    db.add(BookingEvent(booking_id=order.id, status=order.status, actor_id=user.id))


def reserve(db: Session, user: Identity, data: RequestBooking) -> Receipt:
    if user.role != Role.kisan:
        raise HTTPException(403, "Only farmers can book")
    check_actor(db, user, data)
    # Match the inventory/profile lock order: retailer account before pack.
    shop = db.scalar(select(Account).join(StockItem, StockItem.owner_id == Account.id)
                     .where(StockItem.id == data.item_id, Account.active, Account.role == Role.vyapari)
                     .with_for_update(of=Account))
    if not shop:
        raise HTTPException(404, "Listing unavailable")
    item = db.get(StockItem, data.item_id, with_for_update=True)
    profile = db.get(RetailerProfile, shop.id)
    if not item or item.archived or not profile or item.shared_profile_version != profile.version:
        raise HTTPException(404, "Listing unavailable")
    active = db.scalar(select(Booking.id).where(
        Booking.farmer_id == user.id, Booking.item_id == item.id, Booking.status.in_(ACTIVE)
    ))
    if active:
        raise HTTPException(409, "You already have an active booking for this pack.")
    if item.version != data.version or data.bags > item.bags:
        raise HTTPException(409, "Availability changed. Refresh and review the listing.")
    order = Booking(
        farmer_id=user.id, item_id=item.id, bags=data.bags, status="pending",
        price_inr=item.price_inr, shop_name=profile.shop_name,
        district=profile.district, pin_code=profile.pin_code,
    )
    db.add(order)
    log_status(db, order, user)
    item.bags -= order.bags
    item.reserved += order.bags
    record(db, item, "reserve", -order.bags, f"Booking {order.id}")
    return receipt(order, item, user)


def transition(db: Session, user: Identity, booking_id: UUID,
               data: Decision | Ready | Collect) -> Receipt:
    farmer = user.role == Role.kisan
    if farmer != (data.action == "cancel"):
        raise HTTPException(403, "Action not allowed for this role")
    check_actor(db, user, data)
    scope = Booking.farmer_id == user.id if farmer else StockItem.owner_id == user.id
    order = db.scalar(select(Booking).join(StockItem).where(Booking.id == booking_id, scope)
                      .with_for_update(of=Booking))
    if not order:
        raise HTTPException(404, "Booking not found")
    if order.status != data.expected_status or (
        data.action in ("accept", "reject") and order.status != "pending"
    ):
        raise HTTPException(409, "Booking changed. Refresh and review the status.")

    item = db.get(StockItem, order.item_id, with_for_update=True)
    if isinstance(data, Ready):
        order.status = "ready"
        order.instructions = data.instructions
        order.pickup_code = secrets.token_hex(6).upper()
    elif data.action == "accept":
        order.status = "accepted"
    else:
        if isinstance(data, Collect):
            if not secrets.compare_digest(order.pickup_code, data.code.upper()):
                raise HTTPException(409, "Invalid pickup code")
            order.status = "collected"
            delta = 0
        else:
            order.status = "cancelled" if farmer else "rejected"
            delta = order.bags
        order.pickup_code = None
        order.instructions = None
        item.reserved -= order.bags
        item.bags += delta
        record(db, item, "release" if delta else "collect", delta, f"Booking {order.id}")
        if isinstance(data, Collect):
            collection_sale(db, item, order, data.price_inr)
    log_status(db, order, user)
    return receipt(order, item, user)
