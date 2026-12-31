"""Encrypt social tokens at rest. Never log plaintext credentials."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from ...core.config import Settings


def _fernet(settings: Settings) -> Fernet:
    secret = (settings.TOKEN_ENCRYPTION_KEY or settings.JWT_SECRET or "").encode()
    if not secret:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY or JWT_SECRET is required to store social tokens")
    digest = hashlib.sha256(secret).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(settings: Settings, value: str | None) -> str | None:
    if not value:
        return None
    return _fernet(settings).encrypt(value.encode()).decode()


def decrypt_secret(settings: Settings, value: str | None) -> str | None:
    if not value:
        return None
    try:
        return _fernet(settings).decrypt(value.encode()).decode()
    except InvalidToken as error:
        raise RuntimeError("Stored social credential could not be decrypted") from error


def redact(value: str | None) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "********"
    return f"{value[:2]}…{value[-2:]}"
