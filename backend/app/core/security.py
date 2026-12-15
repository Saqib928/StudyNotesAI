"""Password hashing, JWT bearer tokens, and guest key generation."""

import hashlib
import re
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.errors import UnauthorizedError

_USER_KEY_PATTERN = re.compile(r"^(?:guest|usr)_[a-zA-Z0-9_-]{6,60}$")


def hash_password(password: str) -> str:
    """Hash a password with bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(*, user_key: str, username: str) -> str:
    """Issue a signed JWT containing user_key as subject."""
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": user_key,
        "username": username,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, str]:
    """Decode and verify a JWT bearer token."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        sub = payload.get("sub")
        username = payload.get("username")
        if not isinstance(sub, str) or not isinstance(username, str):
            raise UnauthorizedError("Invalid token payload.")
        return {"user_key": sub, "username": username}
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Session expired. Please sign in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid authentication token.") from exc


def generate_guest_key() -> str:
    """Create a unique guest user_key."""
    return f"guest_{uuid.uuid4().hex}"


def is_valid_user_key(value: str | None) -> bool:
    """Validate that a user_key is safe for Redis/DB keys."""
    return bool(value and _USER_KEY_PATTERN.match(value.strip()))


def hash_ip(client_ip: str | None) -> str:
    """One-way salted hash of client IP for privacy-safe abuse protection."""
    secret = get_settings().jwt_secret_key
    return hashlib.sha256(f"{client_ip or 'unknown'}:{secret}".encode()).hexdigest()[:24]
