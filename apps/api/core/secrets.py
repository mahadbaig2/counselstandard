"""Fernet encryption helpers for per-firm provider credentials."""

import base64
import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

from apps.api.core.config import EnvironmentMode, load_settings


def _fernet() -> Fernet:
    settings = load_settings()
    key = (settings.provider_encryption_key or "").strip()
    if not key:
        if settings.environment == EnvironmentMode.TEST:
            digest = hashlib.sha256(f"test-only:{settings.secret_key}".encode()).digest()
            key = base64.urlsafe_b64encode(digest).decode("ascii")
        else:
            raise HTTPException(503, "Provider credential encryption is not configured.")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, TypeError) as exc:
        raise HTTPException(503, "Provider credential encryption key is invalid.") from exc


def encrypt_secret(plaintext: str) -> bytes:
    if not plaintext:
        raise ValueError("Secret cannot be empty.")
    return _fernet().encrypt(plaintext.encode("utf-8"))


def decrypt_secret(ciphertext: bytes) -> str:
    try:
        return _fernet().decrypt(ciphertext).decode("utf-8")
    except InvalidToken as exc:
        raise HTTPException(503, "Stored provider credentials cannot be decrypted.") from exc


def reset_test_key_check() -> bool:
    return bool(os.environ.get("PROVIDER_ENCRYPTION_KEY"))
