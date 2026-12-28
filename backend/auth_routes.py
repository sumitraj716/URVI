"""Authentication HTTP boundary and reusable role checks."""

from collections import defaultdict, deque
from collections.abc import Callable
from threading import Lock
from time import monotonic
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.auth import (
    LIFETIME, Credentials, Identity, authenticate, create_account, digest,
    issue_session, resolve_session,
)
from backend.database import engine
from backend.models import LoginSession, Role

COOKIE = "urvi_session"
_attempts: dict[str, deque[float]] = defaultdict(deque)
_lock = Lock()


def guard_write(
    request: Request, x_urvi_request: Annotated[str | None, Header()] = None
) -> None:
    # Cross-origin JavaScript cannot send this header without a CORS preflight.
    if x_urvi_request != "1":
        raise HTTPException(403, "Missing request header")
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Invalid origin")


def limit_attempts(request: Request) -> None:
    """Bound password work per source for the single-worker development API."""
    host = request.client.host if request.client else "unknown"
    with _lock:
        now = monotonic()
        for key, attempts in list(_attempts.items()):
            while attempts and attempts[0] <= now - 60:
                attempts.popleft()
            if not attempts:
                del _attempts[key]
        if len(_attempts[host]) >= 20:
            raise HTTPException(429, "Try again in a minute", headers={"Retry-After": "60"})
        _attempts[host].append(now)


def current_identity(request: Request) -> Identity:
    token = request.cookies.get(COOKIE)
    if token:
        with Session(engine) as db:
            identity = resolve_session(db, token)
        if identity:
            return identity
    raise HTTPException(401, "Sign in required")


def require_role(role: Role) -> Callable[..., Identity]:
    def authorize(identity: Annotated[Identity, Depends(current_identity)]) -> Identity:
        if identity.role != role:
            raise HTTPException(403, "Access denied")
        return identity
    return authorize


router = APIRouter(prefix="/api", tags=["Authentication"])
writes = [Depends(guard_write), Depends(limit_attempts)]


def sign_in(request: Request, response: Response, credentials: Credentials,
            *, register: bool) -> Identity:
    with Session(engine) as db, db.begin():
        if register:
            account = create_account(db, credentials, Role.kisan)
            if account is None:
                raise HTTPException(409, "Username unavailable")
        else:
            account = authenticate(db, credentials)
            if account is None:
                raise HTTPException(401, "Invalid username or password")
        token = issue_session(db, account, request.cookies.get(COOKIE, ""))
        identity = Identity.from_account(account)

    local = request.url.hostname in {"127.0.0.1", "localhost", "::1"}
    response.set_cookie(
        COOKIE, token, max_age=int(LIFETIME.total_seconds()), path="/api",
        httponly=True, samesite="strict", secure=not local or request.url.scheme == "https",
    )
    return identity


@router.post("/auth/register", status_code=201, dependencies=writes)
def register(request: Request, response: Response, credentials: Credentials) -> Identity:
    return sign_in(request, response, credentials, register=True)


@router.post("/auth/login", dependencies=writes)
def login(request: Request, response: Response, credentials: Credentials) -> Identity:
    return sign_in(request, response, credentials, register=False)


@router.post("/auth/logout", status_code=204, dependencies=[Depends(guard_write)])
def logout(request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE, "")
    with Session(engine) as db, db.begin():
        db.execute(delete(LoginSession).where(LoginSession.token_digest == digest(token)))
    response.delete_cookie(COOKIE, path="/api", httponly=True, samesite="strict")


@router.get("/auth/me")
def me(identity: Annotated[Identity, Depends(current_identity)]) -> Identity:
    return identity


@router.get("/kisan/me")
def kisan(identity: Annotated[Identity, Depends(require_role(Role.kisan))]) -> Identity:
    return identity


@router.get("/vyapari/me")
def vyapari(identity: Annotated[Identity, Depends(require_role(Role.vyapari))]) -> Identity:
    return identity
