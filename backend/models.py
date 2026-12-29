"""Account ownership and revocable sessions."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint, DateTime, Enum, ForeignKey, Index, Numeric, String,
    UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB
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
        CheckConstraint("reserved >= 0 AND bags + reserved <= 1000000000", name="valid_reservation"),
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
    reserved: Mapped[int] = mapped_column(server_default="0")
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


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("bags > 0", name="positive_booking_bags"),
        CheckConstraint("status IN ('pending','accepted','ready','cancelled','rejected','collected')",
                        name="booking_status"),
        CheckConstraint("(status = 'ready') = (pickup_code IS NOT NULL)", name="ready_code"),
        Index("unique_active_booking", "farmer_id", "item_id", unique=True,
              postgresql_where=text("status IN ('pending','accepted','ready')")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    farmer_id: Mapped[UUID] = mapped_column(ForeignKey("urvi.accounts.id"), index=True)
    item_id: Mapped[UUID] = mapped_column(ForeignKey("urvi.stock_items.id"), index=True)
    bags: Mapped[int]
    price_inr: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    shop_name: Mapped[str] = mapped_column(String(120))
    district: Mapped[str] = mapped_column(String(80))
    pin_code: Mapped[str] = mapped_column(String(6))
    status: Mapped[str] = mapped_column(String(12))
    pickup_code: Mapped[str | None] = mapped_column(String(12), unique=True)
    instructions: Mapped[str | None] = mapped_column(String(240))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BookingEvent(Base):
    __tablename__ = "booking_events"
    __table_args__ = (UniqueConstraint("booking_id", "status", name="unique_booking_event"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[UUID] = mapped_column(ForeignKey("urvi.bookings.id", ondelete="CASCADE"))
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("urvi.accounts.id"))
    status: Mapped[str] = mapped_column(String(12))
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Sale(Base):
    __tablename__ = "sales"
    __table_args__ = (
        CheckConstraint("bags > 0 AND price_inr > 0", name="positive_sale"),
        UniqueConstraint("item_id", "stock_version", name="unique_sale_revision"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    item_id: Mapped[UUID] = mapped_column(ForeignKey("urvi.stock_items.id"))
    stock_version: Mapped[int]
    booking_id: Mapped[UUID | None] = mapped_column(ForeignKey("urvi.bookings.id"), unique=True)
    bags: Mapped[int]
    price_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    sold_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class Conversation(Base):
    """One rotating continuation per login. Logout cascades to the draft."""

    __tablename__ = "conversations"

    session_digest: Mapped[bytes] = mapped_column(
        ForeignKey("urvi.login_sessions.token_digest", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(8))
    turn_id: Mapped[UUID] = mapped_column(unique=True)
    state: Mapped[dict] = mapped_column(JSONB)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
