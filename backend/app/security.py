from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from passlib.hash import pbkdf2_sha256

from app.config import get_settings


def hash_password(password: str) -> str:
    return pbkdf2_sha256.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    try:
        return pbkdf2_sha256.verify(password, encoded)
    except (TypeError, ValueError):
        return False


def create_access_token(user_id: UUID, email: str) -> str:
    settings = get_settings()
    expires = datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes)
    return jwt.encode(
        {"sub": str(user_id), "email": email, "exp": expires, "iat": datetime.now(UTC)},
        settings.secret_key,
        algorithm="HS256",
    )


def decode_access_token(token: str) -> dict[str, Any]:
    return jwt.decode(
        token,
        get_settings().secret_key,
        algorithms=["HS256"],
        options={"require": ["sub", "exp"]},
    )
