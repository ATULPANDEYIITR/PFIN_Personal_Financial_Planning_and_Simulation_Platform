"""Create the first PFIN administrator from an interactive terminal."""

from __future__ import annotations

import argparse
import getpass
import re
import sys

from sqlalchemy import func, select

from .database import get_session_factory
from .models import User
from .security import hash_password


def main() -> int:
    parser = argparse.ArgumentParser(description="Create the first PFIN administrator account.")
    parser.add_argument("--email", required=True, help="Administrator sign-in email")
    parser.add_argument("--name", required=True, help="Administrator display name")
    args = parser.parse_args()

    email = args.email.strip().casefold()
    name = args.name.strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        parser.error("--email must be a valid email address")
    if not 2 <= len(name) <= 100:
        parser.error("--name must contain between 2 and 100 characters")

    password = getpass.getpass("Administrator password (12-128 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        print("Passwords do not match.", file=sys.stderr)
        return 2
    if not 12 <= len(password) <= 128:
        print("Password must contain between 12 and 128 characters.", file=sys.stderr)
        return 2

    with get_session_factory()() as db:
        user_count = db.scalar(select(func.count()).select_from(User)) or 0
        if user_count:
            print("Bootstrap refused: users already exist. Ask an administrator to provision accounts.", file=sys.stderr)
            return 2
        user = User(
            email=email,
            display_name=name,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
            must_change_password=False,
        )
        db.add(user)
        db.commit()
        print("Administrator account created for " + email + ".")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
