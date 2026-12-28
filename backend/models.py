"""Account ownership and revocable sessions."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Numeric, String, func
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
