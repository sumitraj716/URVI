"""Account ownership and revocable sessions."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class Role(StrEnum):
    kisan = "kisan"
    vyapari = "vyapari"


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    username: Mapped[str] = mapped_column(String(40), unique=True)
    password_hash: Mapped[str]
    role: Mapped[Role] = mapped_column(
        Enum(Role, native_enum=False, create_constraint=True, name="account_role")
    )
    active: Mapped[bool] = mapped_column(default=True)


class LoginSession(Base):
    __tablename__ = "login_sessions"

    token_digest: Mapped[bytes] = mapped_column(primary_key=True)
    account_id: Mapped[UUID] = mapped_column(
        ForeignKey("urvi.accounts.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class ProfileFields:
    account_id: Mapped[UUID] = mapped_column(
        ForeignKey("urvi.accounts.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str] = mapped_column(String(100))
    district: Mapped[str] = mapped_column(String(80))
    pin_code: Mapped[str] = mapped_column(String(6))
    version: Mapped[int]


class FarmerProfile(ProfileFields, Base):
    __tablename__ = "farmer_profiles"
    __table_args__ = (CheckConstraint("area_acres > 0", name="positive_area"),)

    village: Mapped[str] = mapped_column(String(100))
    main_crop: Mapped[str] = mapped_column(String(80))
    area_acres: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))


class RetailerProfile(ProfileFields, Base):
    __tablename__ = "retailer_profiles"

    shop_name: Mapped[str] = mapped_column(String(120))
    shop_address: Mapped[str] = mapped_column(String(240))


class ProfileEvent(Base):
    __tablename__ = "profile_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[UUID] = mapped_column(
        ForeignKey("urvi.accounts.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(8))
    version: Mapped[int]
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StockItem(Base):
    __tablename__ = "stock_items"
    __table_args__ = (
        UniqueConstraint("owner_id", "name_key", "bag_kg", name="unique_shop_pack"),
        CheckConstraint("bag_kg > 0 AND bags >= 0 AND threshold >= 0", name="stock_bounds"),
        CheckConstraint("price_inr > 0", name="positive_price"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("urvi.accounts.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str]
    bag_kg: Mapped[Decimal] = mapped_column(Numeric(7, 3))
    bags: Mapped[int]
    threshold: Mapped[int]
    price_inr: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    shared_profile_version: Mapped[int | None]
    archived: Mapped[bool]
    version: Mapped[int]


class StockEvent(Base):
    __tablename__ = "stock_events"
    __table_args__ = (UniqueConstraint("item_id", "version", name="unique_stock_revision"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[UUID] = mapped_column(
        ForeignKey("urvi.stock_items.id", ondelete="CASCADE")
    )
    version: Mapped[int]
    action: Mapped[str] = mapped_column(String(20))
    delta: Mapped[int]
    balance: Mapped[int]
    reason: Mapped[str] = mapped_column(String(160))
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
