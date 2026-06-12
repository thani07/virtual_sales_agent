"""
Auth service — JWT access/refresh tokens, password hashing, role-based dependencies.
"""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from .. import models, enums
from ..database import get_db, settings

# ── Password hashing ──
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


# ── JWT tokens ──

def create_access_token(customer_id: str, role: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": customer_id,
        "role": role,
        "type": "access",
        "exp": expires,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(customer_id: str, role: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
    payload = {
        "sub": customer_id,
        "role": role,
        "type": "refresh",
        "exp": expires,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        return payload
    except JWTError:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ── Dependencies ──

security = HTTPBearer()


def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> models.Customer:
    """Extract and validate the current user from the access token."""
    payload = decode_token(creds.credentials)

    if payload.get("type") != "access":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token type")

    customer_id = payload.get("sub")
    if not customer_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token payload")

    customer = db.get(models.Customer, uuid.UUID(customer_id))
    if not customer:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    if not customer.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is deactivated")

    return customer


def require_admin(
    current_user: models.Customer = Depends(get_current_user),
) -> models.Customer:
    """Only allow admin users."""
    if current_user.role != enums.UserRole.admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return current_user


def require_customer(
    current_user: models.Customer = Depends(get_current_user),
) -> models.Customer:
    """Any authenticated user (customer or admin)."""
    return current_user