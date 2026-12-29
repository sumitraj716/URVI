"""Authenticated retailer sales API."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.auth_routes import guard_write
from backend.database import engine
from backend.inventory_routes import Owner
from backend.sales import Period, SaleReceipt, Summary, WalkIn, sales_summary, walk_in

router = APIRouter(prefix="/api/vyapari/sales", tags=["Sales"])


@router.get("")
def report(user: Owner, period: Period = "today") -> Summary:
    with Session(engine) as db:
        return sales_summary(db, user, period)


@router.post("", status_code=201, dependencies=[Depends(guard_write)])
def sell(user: Owner, data: WalkIn) -> SaleReceipt:
    with Session(engine) as db, db.begin():
        return walk_in(db, user, data)
