"""Whole-bag stock ledger. All writes and their events commit together."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import Identity
from backend.models import Account, RetailerProfile, Role, StockEvent, StockItem
from backend.profiles import Text

MAX_BAGS = 1_000_000_000
Count = Annotated[StrictInt, Field(ge=0, le=MAX_BAGS)]
Price = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    confirmed: StrictBool


class NewItem(Command):
    name: Text = Field(max_length=100)
    bag_kg: Decimal = Field(gt=0, max_digits=7, decimal_places=3)
    bags: Count
    threshold: Count
    price_inr: Price | None = None


class Edit(Command):
    version: StrictInt = Field(gt=0)


class Adjustment(Edit):
    action: Literal["receive", "remove"]
    bags: StrictInt = Field(gt=0, le=MAX_BAGS)
    reason: Text = Field(max_length=160)


class Settings(Edit):
    action: Literal["settings"]
    threshold: Count
    price_inr: Price | None
    shared_profile_version: StrictInt | None = Field(gt=0)


class Lifecycle(Edit):
    action: Literal["archive", "restore"]


class Item(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    bag_kg: Decimal
    bags: int
    threshold: int
    price_inr: Decimal | None
    archived: bool
    version: int
    shared: bool
    low_stock: bool
    reserved: int


class Event(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    action: str
    delta: int
    balance: int
    reason: str
    saved_at: datetime


class Listing(BaseModel):
    version: int
    id: UUID
    name: str
    bag_kg: Decimal
    bags: int
    price_inr: Decimal | None
    shop_name: str
    district: str
    pin_code: str


def snapshot(row: StockItem, profile: RetailerProfile | None) -> Item:
    return Item(
        id=row.id, reserved=row.reserved, name=row.name, bag_kg=row.bag_kg, bags=row.bags,
        threshold=row.threshold, price_inr=row.price_inr, archived=row.archived,
        version=row.version, low_stock=not row.archived and row.bags <= row.threshold,
        shared=profile is not None and row.shared_profile_version == profile.version,
    )


def shop_inventory(db: Session, user: Identity) -> list[Item]:
    profile = db.get(RetailerProfile, user.id)
    rows = db.scalars(select(StockItem).filter_by(owner_id=user.id).order_by(
        StockItem.name_key, StockItem.bag_kg
    ))
    return [snapshot(row, profile) for row in rows]


def listings(db: Session) -> list[Listing]:
    query = (
        select(StockItem.id, StockItem.version, StockItem.name, StockItem.bag_kg, StockItem.bags,
               StockItem.price_inr, RetailerProfile.shop_name, RetailerProfile.district,
               RetailerProfile.pin_code)
        .join(Account, StockItem.owner_id == Account.id)
        .join(RetailerProfile, RetailerProfile.account_id == Account.id)
        .where(Account.active, Account.role == Role.vyapari, ~StockItem.archived,
               StockItem.bags > 0, StockItem.shared_profile_version == RetailerProfile.version)
        .order_by(StockItem.name_key, RetailerProfile.shop_name)
    )
    return [Listing.model_validate(row) for row in db.execute(query).mappings()]


def owned_item(db: Session, owner: UUID, item_id: UUID, *, lock: bool = False) -> StockItem:
    query = select(StockItem).filter_by(id=item_id, owner_id=owner)
    row = db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "Item not found")
    return row


def begin_write(db: Session, user: Identity, command: Command) -> None:
    if not command.confirmed:
        raise HTTPException(422, "Confirmation required")
    # Use the same lock order as profile updates, including when no item exists yet.
    account = db.get(Account, user.id, with_for_update=True)
    if not account or not account.active or account.role != Role.vyapari:
        raise HTTPException(403, "Account changed")


def record(db: Session, row: StockItem, action: str, delta: int, reason: str) -> Item:
    row.version += 1
    db.flush()
    db.refresh(row)
    db.add(StockEvent(item_id=row.id, version=row.version, action=action,
                      delta=delta, balance=row.bags, reason=reason))
    return snapshot(row, db.get(RetailerProfile, row.owner_id))


def create_item(db: Session, user: Identity, data: NewItem) -> Item:
    begin_write(db, user, data)
    name = " ".join(data.name.split())
    existing = db.scalar(select(StockItem.id).filter_by(
        owner_id=user.id, name_key=name.casefold(), bag_kg=data.bag_kg,
    ))
    if existing:
        raise HTTPException(409, "This pack already exists. Check active and archived items.")
    row = StockItem(owner_id=user.id, name=name, name_key=name.casefold(),
                    bag_kg=data.bag_kg, bags=data.bags, threshold=data.threshold,
                    price_inr=data.price_inr, version=0, archived=False)
    db.add(row)
    return record(db, row, "create", data.bags, "Opening stock")


def edit_item(db: Session, user: Identity, item_id: UUID,
              data: Adjustment | Settings | Lifecycle) -> Item:
    begin_write(db, user, data)
    row = owned_item(db, user.id, item_id, lock=True)
    if row.version != data.version or row.archived != (data.action == "restore"):
        raise HTTPException(409, "Stock changed. Refresh before editing.")
    delta = 0
    if isinstance(data, Adjustment):
        delta = data.bags if data.action == "receive" else -data.bags
        if not 0 <= row.bags + delta <= MAX_BAGS - row.reserved:
            raise HTTPException(409, "Resulting stock is outside the allowed range.")
        row.bags += delta
        reason = data.reason
    elif isinstance(data, Settings):
        profile = db.get(RetailerProfile, user.id)
        if data.shared_profile_version is not None and (
            profile is None or profile.version != data.shared_profile_version
        ):
            raise HTTPException(409, "Shop profile changed. Review it before sharing.")
        row.threshold = data.threshold
        row.price_inr = data.price_inr
        row.shared_profile_version = data.shared_profile_version
        reason = "Settings · " + ("shared" if data.shared_profile_version else "private")
    else:
        if row.bags or row.reserved:
            raise HTTPException(409, "Only empty items can be archived.")
        row.archived = data.action == "archive"
        row.shared_profile_version = None
        reason = "Archived" if row.archived else "Restored"
    return record(db, row, data.action, delta, reason)
