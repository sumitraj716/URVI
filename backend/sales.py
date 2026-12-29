"""Shop-scoped sales, priced in INR per bag."""

from collections.abc import Callable
from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import BaseModel, Field, StrictInt
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import Identity
from backend.inventory import MAX_BAGS, Edit, Price, begin_write, owned_item, record
from backend.models import Booking, Sale, StockItem

IST = ZoneInfo("Asia/Kolkata")
Period = Literal["today", "7d", "30d", "all"]


class WalkIn(Edit):
    item_id: UUID
    bags: StrictInt = Field(gt=0, le=MAX_BAGS)
    price_inr: Price


class SaleReceipt(BaseModel):
    id: UUID
    booking_id: UUID | None
    sold_at: datetime
    item_id: UUID
    name: str
    bag_kg: Decimal
    bags: int
    price_inr: Decimal
    total_inr: Decimal


class Summary(BaseModel):
    period: Period
    bags: int
    total_inr: Decimal
    sales: list[SaleReceipt]


def receipt(row: Sale, item: StockItem) -> SaleReceipt:
    return SaleReceipt(
        id=row.id, booking_id=row.booking_id, sold_at=row.sold_at,
        item_id=item.id, name=item.name, bag_kg=item.bag_kg,
        bags=row.bags, price_inr=row.price_inr, total_inr=row.bags * row.price_inr,
    )


def walk_in(db: Session, user: Identity, data: WalkIn) -> SaleReceipt:
    begin_write(db, user, data)
    item = owned_item(db, user.id, data.item_id, lock=True)
    if item.archived or item.version != data.version or item.bags < data.bags:
        raise HTTPException(409, "Stock changed or insufficient. Refresh and review the pack.")
    item.bags -= data.bags
    record(db, item, "sale", -data.bags, "Walk-in sale")
    row = Sale(item_id=item.id, stock_version=item.version, bags=data.bags,
               price_inr=data.price_inr, booking_id=None)
    db.add(row)
    db.flush()
    db.refresh(row)
    return receipt(row, item)


def collection_sale(db: Session, item: StockItem, order: Booking, agreed: Decimal | None) -> None:
    """The collection transaction has already consumed the hold and logged stock."""
    if order.price_inr is None:
        if agreed is None:
            raise HTTPException(422, "Enter the agreed price per bag.")
        order.price_inr = agreed
    elif agreed is not None and agreed != order.price_inr:
        raise HTTPException(409, "The booked price cannot be changed.")
    db.add(Sale(item_id=item.id, stock_version=item.version, bags=order.bags,
                price_inr=order.price_inr, booking_id=order.id))


def period_bounds(period: Period) -> tuple[datetime, datetime] | None:
    if period == "all":
        return None
    days = {"today": 1, "7d": 7, "30d": 30}[period]
    midnight = datetime.combine(datetime.now(IST).date(), time.min, IST)
    return midnight - timedelta(days=days - 1), midnight + timedelta(days=1)


def sales_summary(db: Session, user: Identity, period: Period,
                  matches: Callable[[str], bool] | None = None) -> Summary:
    query = select(Sale, StockItem).join(StockItem).where(StockItem.owner_id == user.id)
    bounds = period_bounds(period)
    if bounds:
        query = query.where(Sale.sold_at >= bounds[0], Sale.sold_at < bounds[1])
    rows = db.execute(query.order_by(Sale.sold_at.desc(), Sale.id))
    sales = [receipt(row, item) for row, item in rows if matches is None or matches(item.name)]
    return Summary(period=period, bags=sum(s.bags for s in sales),
                   total_inr=sum((s.total_inr for s in sales), Decimal("0.00")), sales=sales)
