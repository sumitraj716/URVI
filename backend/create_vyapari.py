"""Provision a retailer from a trusted terminal without password arguments."""

from getpass import getpass
from hmac import compare_digest

from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.auth import Credentials, create_account
from backend.database import engine
from backend.models import Role


def main() -> None:
    name = input("Vyapari username: ")
    password = getpass("Password (15–128 characters): ")
    if not compare_digest(password.encode(), getpass("Repeat password: ").encode()):
        raise SystemExit("Passwords differ")
    try:
        credentials = Credentials(username=name, password=password)
    except ValidationError:
        raise SystemExit("Invalid username or password format. See README.") from None
    with Session(engine) as db, db.begin():
        if create_account(db, credentials, Role.vyapari) is None:
            raise SystemExit("Username unavailable")
    print("Vyapari account created.")


if __name__ == "__main__":
    main()
