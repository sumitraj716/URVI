"""Validated, owner-scoped profile reads and confirmed replacements."""

from decimal import Decimal
from typing import Annotated, Generic, TypeVar
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import Identity
from backend.auth_routes import guard_write, require_role
from backend.database import engine
from backend.models import Account, FarmerProfile, ProfileEvent, RetailerProfile, Role

Text = Annotated[str, StringConstraints(min_length=1, pattern=r"^[^\x00-\x1f\x7f]+$")]


class CommonDetails(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, from_attributes=True)

    full_name: Text = Field(max_length=100)
    district: Text = Field(max_length=80)
    pin_code: str = Field(pattern=r"^[1-9][0-9]{5}$")


class FarmDetails(CommonDetails):
    village: Text = Field(max_length=100)
    main_crop: Text = Field(max_length=80)
    area_acres: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=3)


class ShopDetails(CommonDetails):
    shop_name: Text = Field(max_length=120)
    shop_address: Text = Field(max_length=240)


Details = TypeVar("Details", FarmDetails, ShopDetails)


class Profile(BaseModel, Generic[Details]):
    version: int
    details: Details


class Change(BaseModel, Generic[Details]):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(strict=True, ge=0)
    confirmed: StrictBool
    details: Details


def read_profile(user: Identity, schema: type[Details], expected: UUID | None) -> Profile[Details] | None:
    table = FarmerProfile if user.role == Role.kisan else RetailerProfile
    if expected is not None and expected != user.id:
        raise HTTPException(403, "Account changed")
    with Session(engine) as db:
        row = db.get(table, user.id)
        if row is None:
            return None
        return Profile(version=row.version, details=schema.model_validate(row))


def save_profile(user: Identity, expected: UUID, change: Change[Details]) -> Profile[Details]:
    # The browser's expectation detects account switches. Only the session selects the row.
    if user.id != expected:
        raise HTTPException(403, "Account changed")
    if not change.confirmed:
        raise HTTPException(422, "Confirmation required")
    table = FarmerProfile if user.role == Role.kisan else RetailerProfile
    with Session(engine) as db, db.begin():
        # Lock the parent even for concurrent first saves when the profile doesn't exist.
        account = db.scalar(select(Account).where(Account.id == user.id).with_for_update())
        if not account or not account.active or account.role != user.role:
            raise HTTPException(403, "Account changed")
        row = db.get(table, user.id)
        if change.version != (row.version if row else 0):
            raise HTTPException(409, "Profile changed. Reload before editing.")
        if row is None:
            row = table(account_id=user.id)
            db.add(row)
        for field, value in change.details.model_dump().items():
            setattr(row, field, value)
        version = change.version + 1
        row.version = version
        db.add(ProfileEvent(account_id=user.id, role=user.role.value, version=version))
    return Profile(version=version, details=change.details)


router = APIRouter(prefix="/api", tags=["Profiles"])
Farmer = Annotated[Identity, Depends(require_role(Role.kisan))]
Retailer = Annotated[Identity, Depends(require_role(Role.vyapari))]
ExpectedAccount = Annotated[UUID, Header(alias="X-URVI-Account")]


@router.get("/kisan/profile")
def get_farm(user: Farmer, x_urvi_account: UUID | None = Header(None)) -> Profile[FarmDetails] | None:
    return read_profile(user, FarmDetails, x_urvi_account)


@router.put("/kisan/profile", dependencies=[Depends(guard_write)])
def put_farm(user: Farmer, expected: ExpectedAccount, change: Change[FarmDetails]) -> Profile[FarmDetails]:
    return save_profile(user, expected, change)


@router.get("/vyapari/profile")
def get_shop(user: Retailer, x_urvi_account: UUID | None = Header(None)) -> Profile[ShopDetails] | None:
    return read_profile(user, ShopDetails, x_urvi_account)


@router.put("/vyapari/profile", dependencies=[Depends(guard_write)])
def put_shop(user: Retailer, expected: ExpectedAccount, change: Change[ShopDetails]) -> Profile[ShopDetails]:
    return save_profile(user, expected, change)
