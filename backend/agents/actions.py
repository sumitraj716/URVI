"""Build read-only previews and apply the exact reviewed operation via business services."""

from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from sqlalchemy.orm import Session

from backend.agents.language import product_terms
from backend.auth import Identity
from backend.bookings import ACTIVE, Decision, Ready, RequestBooking, history, reserve, transition
from backend.inventory import MAX_BAGS, Adjustment, Price, edit_item, listings, shop_inventory
from backend.models import Role
from backend.profiles import Text
from backend.sales import WalkIn, walk_in

Action = Literal["book", "cancel", "accept", "reject", "ready", "receive", "remove", "sale"]
ALLOWED = {
    Role.kisan: {"book", "cancel"},
    Role.vyapari: {"accept", "reject", "ready", "receive", "remove", "sale"},
}
STOCK = {"book", "receive", "remove", "sale"}


class Fields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    action: Action | None = None
    product: Text | None = Field(default=None, max_length=80)
    pin_code: str | None = Field(default=None, pattern=r"^[1-9][0-9]{5}$")
    target_id: UUID | None = None
    bags: StrictInt | None = Field(default=None, gt=0, le=MAX_BAGS)
    price_inr: Price | None = None
    reason: Text | None = Field(default=None, max_length=160)
    instructions: Text | None = Field(default=None, max_length=240)


class Target(BaseModel):
    id: UUID
    name: str
    bag_kg: Decimal
    bags: int
    price_inr: Decimal | None = None
    shop_name: str | None = None
    district: str | None = None
    pin_code: str | None = None
    status: str | None = None
    version: int | None = None
    reserved: int | None = None


class Review(BaseModel):
    action: Action
    target: Target
    bags: int
    price_inr: Decimal | None = None
    total_inr: Decimal | None = None
    available_after: int | None = None
    reason: str | None = None
    instructions: str | None = None


class Preview(BaseModel):
    missing: list[str] = Field(default_factory=list)
    choices: list[Target] = Field(default_factory=list)
    review: Review | None = None


def authorize(user: Identity, action: Action) -> None:
    if action not in ALLOWED[user.role]:
        raise HTTPException(403, "Action not allowed for this role")


def candidates(db: Session, user: Identity, fields: Fields) -> list[Target]:
    action = fields.action
    if action == "book":
        rows = listings(db)
    elif action in STOCK:
        rows = [item for item in shop_inventory(db, user) if not item.archived]
    else:
        statuses = ACTIVE if action == "cancel" else ("accepted",) if action == "ready" else ("pending",)
        rows = [order for order in history(db, user) if order.status in statuses]
    aliases = product_terms(fields.product, set())
    return [Target.model_validate(row, from_attributes=True) for row in rows
            if (not fields.target_id or row.id == fields.target_id)
            and (not fields.pin_code or row.pin_code == fields.pin_code)
            and (not aliases or any(term in row.name.casefold() for term in aliases))]


def preview(db: Session, user: Identity, fields: Fields) -> Preview:
    action = fields.action
    if action is None:
        raise HTTPException(422, "Choose an action")
    authorize(user, action)
    if (fields.bags is not None and action not in STOCK
            or fields.price_inr is not None and action != "sale"
            or fields.reason and action not in ("receive", "remove")
            or fields.instructions and action != "ready"
            or fields.pin_code and user.role != Role.kisan):
        raise HTTPException(422, "Unexpected action details")
    choices = candidates(db, user, fields)
    if not choices and fields.target_id:
        raise HTTPException(404, "Selection unavailable")
    if len(choices) != 1 or not (fields.target_id or fields.product):
        return Preview(missing=["target_id"], choices=choices[:10])
    item = choices[0]
    fields.target_id = item.id
    missing = []
    if action in STOCK and fields.bags is None:
        missing.append("bags")
    if action in ("receive", "remove") and not fields.reason:
        missing.append("reason")
    if action == "ready" and not fields.instructions:
        missing.append("instructions")
    price = fields.price_inr if fields.price_inr is not None else item.price_inr
    if action == "sale" and price is None:
        missing.append("price_inr")
    if missing:
        return Preview(missing=missing, choices=choices)
    bags = fields.bags or item.bags
    remaining = None
    if action in STOCK:
        remaining = item.bags + (bags if action == "receive" else -bags)
        if not 0 <= remaining <= MAX_BAGS - (item.reserved or 0):
            raise HTTPException(409, "Quantity unavailable. Review the stock.")
    if action in ("receive", "remove"):
        price = None
    return Preview(review=Review(
        action=action, target=item, bags=bags, price_inr=price,
        total_inr=price * bags if price is not None else None, available_after=remaining,
        reason=fields.reason, instructions=fields.instructions,
    ))


class Outcome(BaseModel):
    action: Action
    id: UUID
    status: str
    bags: int
    total_inr: Decimal | None = None


def apply_review(db: Session, user: Identity, review: Review) -> Outcome:
    action, target = review.action, review.target
    authorize(user, action)
    if action in STOCK:
        data = dict(version=target.version, bags=review.bags, confirmed=True)
        if action == "sale":
            sale = walk_in(db, user, WalkIn(item_id=target.id, price_inr=review.price_inr, **data))
            return Outcome(action=action, id=sale.id, status="recorded", bags=sale.bags,
                           total_inr=sale.total_inr)
        if action in ("receive", "remove"):
            item = edit_item(db, user, target.id, Adjustment(action=action, reason=review.reason, **data))
            return Outcome(action=action, id=item.id, status="updated", bags=item.bags)
        order = reserve(db, user, RequestBooking(item_id=target.id, **data))
    else:
        if action == "ready":
            command = Ready(action=action, expected_status=target.status,
                            instructions=review.instructions, confirmed=True)
        else:
            command = Decision(action=action, expected_status=target.status, confirmed=True)
        order = transition(db, user, target.id, command)
    return Outcome(action=action, id=order.id, status=order.status, bags=order.bags,
                   total_inr=order.total_inr)
