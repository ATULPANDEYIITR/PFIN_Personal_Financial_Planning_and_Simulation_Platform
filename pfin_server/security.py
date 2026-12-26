"""Password hashing and one-way token digests."""

from __future__ import annotations

import hashlib
import secrets

from pwdlib import PasswordHash


_passwords = PasswordHash.recommended()
_dummy_password_hash = _passwords.hash("PFIN-invalid-user-password-only")


def hash_password(password: str) -> str:
    return _passwords.hash(password)


def verify_password(password: str, encoded_hash: str) -> bool:
    return _passwords.verify(password, encoded_hash)


def verify_dummy_password(password: str) -> None:
    """Perform an Argon2 verification when the requested account does not exist."""
    _passwords.verify(password, _dummy_password_hash)


def new_secret() -> str:
    return secrets.token_urlsafe(32)


def token_digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
