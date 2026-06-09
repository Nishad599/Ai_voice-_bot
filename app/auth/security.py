from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from jose import JWTError, jwt
from pwdlib import PasswordHash

from app.config import settings

# pwdlib recommended password hasher (uses Argon2)
password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Hash plain password using pwdlib recommended hasher."""
    return password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify standard plain password against stored hash."""
    return password_hasher.verify(plain_password, hashed_password)


def create_token(
    subject: str,
    token_type: str,
    expires_delta: timedelta,
    additional_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """Generate generic JWT token containing subject and expiry."""
    now = datetime.now(timezone.utc)
    expire = now + expires_delta

    to_encode = {
        "sub": subject,
        "type": token_type,
        "iat": now,
        "exp": expire,
    }

    if additional_claims:
        to_encode.update(additional_claims)

    secret = (
        settings.REFRESH_SECRET_KEY
        if token_type == "refresh"
        else settings.SECRET_KEY
    )

    return jwt.encode(to_encode, secret, algorithm=settings.JWT_ALGORITHM)


import uuid


def create_access_token(
    user_id: str, role: str, additional_claims: Optional[Dict[str, Any]] = None
) -> str:
    """Create short-lived JWT access token."""
    claims = {"role": role, "jti": str(uuid.uuid4())}
    if additional_claims:
        claims.update(additional_claims)

    return create_token(
        subject=user_id,
        token_type="access",
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        additional_claims=claims,
    )


def create_refresh_token(user_id: str) -> str:
    """Create long-lived JWT refresh token."""
    return create_token(
        subject=user_id,
        token_type="refresh",
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def decode_token(token: str, token_type: str = "access") -> Dict[str, Any]:
    """Decode and validate a JWT token."""
    secret = (
        settings.REFRESH_SECRET_KEY
        if token_type == "refresh"
        else settings.SECRET_KEY
    )
    try:
        payload = jwt.decode(
            token, secret, algorithms=[settings.JWT_ALGORITHM]
        )
        if payload.get("type") != token_type:
            raise JWTError("Invalid token type")
        return payload
    except JWTError as e:
        raise JWTError(f"Token decoding failed: {e}")
