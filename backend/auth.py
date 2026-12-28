"""Credential handling and server-side session management."""

import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Self
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from pydantic import BaseModel, ConfigDict, SecretStr, field_validator
from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.models import Account, LoginSession, Role

LIFETIME = timedelta(hours=8)
hasher = PasswordHasher()
# Unknown accounts follow the password verification path too.
_dummy_hash = hasher.hash(secrets.token_urlsafe(32))


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str
    password: SecretStr

    @field_validator("username")
    @classmethod
    def normalize(cls, name: str) -> str:
        name = name.strip().lower()
        if not re.fullmatch(r"[a-z0-9_]{3,40}", name):
            raise ValueError("Use 3–40 letters, numbers or underscores")
        return name

    @field_validator("password")
    @classmethod
    def validate_password(cls, secret: SecretStr) -> SecretStr:
        value = secret.get_secret_value()
        if not 15 <= len(value) <= 128 or not value.strip():
            raise ValueError("Use a password of 15–128 characters")
        return secret


class Identity(BaseModel):
    id: UUID
    username: str
    role: Role

    @classmethod
    def from_account(cls, account: Account) -> Self:
        return cls(id=account.id, username=account.username, role=account.role)


def create_account(db: Session, credentials: Credentials, role: Role) -> Account | None:
    statement = (
        insert(Account)
        .values(username=credentials.username, role=role,
                password_hash=hasher.hash(credentials.password.get_secret_value()))
        .on_conflict_do_nothing(index_elements=[Account.username])
        .returning(Account)
    )
    return db.scalar(statement)


def authenticate(db: Session, credentials: Credentials) -> Account | None:
    account = db.scalar(select(Account).where(Account.username == credentials.username))
    stored = account.password_hash if account else _dummy_hash
    try:
        hasher.verify(stored, credentials.password.get_secret_value())
    except VerifyMismatchError:
        return None
    return account if account and account.active else None


def digest(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def issue_session(db: Session, account: Account, old_token: str) -> str:
    db.execute(delete(LoginSession).where(or_(
        LoginSession.token_digest == digest(old_token),
        LoginSession.expires_at <= func.now(),
    )))
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(token_digest=digest(token), account_id=account.id,
                        expires_at=datetime.now(UTC) + LIFETIME))
    return token


def resolve_session(db: Session, token: str) -> Identity | None:
    account = db.scalar(
        select(Account).join(LoginSession).where(
            LoginSession.token_digest == digest(token),
            LoginSession.expires_at > func.now(),
            Account.active.is_(True),
        )
    )
    return Identity.from_account(account) if account else None
