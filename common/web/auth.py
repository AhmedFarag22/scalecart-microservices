"""Authentication and authorization utilities."""

import os
import secrets
from uuid import UUID
from datetime import datetime, timezone, timedelta

import jwt
from fastapi import FastAPI, HTTPException, Depends, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from common.database import tx, scalar


bearer = HTTPBearer(auto_error=False)
secret = os.environ["JWT_SECRET"]
algorithm = "HS256"


def token_for(user_id, role):
    """Generate a JWT token for a user."""
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "role": role,
            "iat": now,
            "exp": now + timedelta(minutes=60),
            "iss": "scalecart",
            "aud": "scalecart-api",
        },
        secret,
        algorithm=algorithm,
    )


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    """Extract and validate current user from JWT token."""
    try:
        if not credentials:
            raise ValueError()
        payload = jwt.decode(
            credentials.credentials,
            secret,
            algorithms=[algorithm],
            issuer="scalecart",
            audience="scalecart-api",
            options={"require": ["sub", "role", "iat", "exp"]},
        )
        payload["sub"] = UUID(payload["sub"])
        if payload["role"] not in {"admin", "customer"}:
            raise ValueError()
        return payload
    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError):
        raise HTTPException(
            401,
            "Invalid or expired credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


def admin(user=Depends(current_user)):
    """Require admin role."""
    if user["role"] != "admin":
        raise HTTPException(403, "Admin access required")
    return user


def customer(user=Depends(current_user)):
    """Require customer role."""
    if user["role"] != "customer":
        raise HTTPException(403, "Customer access required")
    return user


def internal(x_internal_key: str = Header(default="")):
    """Validate internal service-to-service API key."""
    expected = os.environ.get("INTERNAL_API_KEY", "")
    if not expected or not secrets.compare_digest(x_internal_key.encode(), expected.encode()):
        raise HTTPException(403, "Invalid service credentials")