"""
Auth router — login, refresh token, current user, register, set password.
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, enums
from ..database import get_db
from ..services.auth import (
    hash_password, verify_password,
    create_access_token, create_refresh_token, decode_token,
    get_current_user, require_admin,
)

router = APIRouter(prefix="/auth", tags=["auth"])


# ── Schemas ──

class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    customer_id: str
    role: str
    name: str | None = None

class RefreshRequest(BaseModel):
    refresh_token: str

class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    company: str | None = None
    phone: str | None = None

class SetPasswordRequest(BaseModel):
    email: str
    password: str

class MeResponse(BaseModel):
    customer_id: str
    name: str | None
    email: str | None
    company: str | None
    phone: str | None
    role: str
    is_active: bool
    last_login_at: datetime | None


# ── Endpoints ──

@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate with email + password. Returns access + refresh tokens."""

    customer = db.scalar(
        select(models.Customer).where(models.Customer.email == payload.email)
    )

    if not customer:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")

    if not customer.password_hash:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Password not set. Use /auth/set-password first.",
        )

    if not verify_password(payload.password, customer.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")

    if not customer.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is deactivated")

    # Update last login
    customer.last_login_at = datetime.now(timezone.utc)
    db.commit()

    return TokenResponse(
        access_token=create_access_token(str(customer.id), customer.role),
        refresh_token=create_refresh_token(str(customer.id), customer.role),
        customer_id=str(customer.id),
        role=customer.role,
        name=customer.name,
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    """Exchange a refresh token for a new access + refresh token pair."""

    token_data = decode_token(payload.refresh_token)

    if token_data.get("type") != "refresh":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token type")

    customer_id = token_data.get("sub")
    customer = db.get(models.Customer, uuid.UUID(customer_id))

    if not customer or not customer.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive")

    return TokenResponse(
        access_token=create_access_token(str(customer.id), customer.role),
        refresh_token=create_refresh_token(str(customer.id), customer.role),
        customer_id=str(customer.id),
        role=customer.role,
        name=customer.name,
    )


@router.get("/me", response_model=MeResponse)
def get_me(current_user: models.Customer = Depends(get_current_user)):
    """Get current authenticated user's profile."""
    return MeResponse(
        customer_id=str(current_user.id),
        name=current_user.name,
        email=current_user.email,
        company=current_user.company,
        phone=current_user.phone,
        role=current_user.role,
        is_active=current_user.is_active,
        last_login_at=current_user.last_login_at,
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new customer account."""

    existing = db.scalar(
        select(models.Customer).where(models.Customer.email == payload.email)
    )
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")

    customer = models.Customer(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        company=payload.company,
        phone=payload.phone,
        role=enums.UserRole.customer,
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)

    return TokenResponse(
        access_token=create_access_token(str(customer.id), customer.role),
        refresh_token=create_refresh_token(str(customer.id), customer.role),
        customer_id=str(customer.id),
        role=customer.role,
        name=customer.name,
    )


@router.post("/set-password")
def set_password(payload: SetPasswordRequest, db: Session = Depends(get_db)):
    """
    Set password for existing seeded customers who don't have one yet.
    Only works if password_hash is currently NULL.
    """

    customer = db.scalar(
        select(models.Customer).where(models.Customer.email == payload.email)
    )
    if not customer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

    if customer.password_hash:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Password already set. Use login instead.",
        )

    customer.password_hash = hash_password(payload.password)
    db.commit()

    return {"message": f"Password set for {payload.email}. You can now login."}


# ── Admin: set any user's role ──

@router.patch("/users/{customer_id}/role")
def update_user_role(
    customer_id: uuid.UUID,
    new_role: enums.UserRole,
    db: Session = Depends(get_db),
    admin: models.Customer = Depends(require_admin),
):
    """Admin-only: change a user's role."""
    customer = db.get(models.Customer, customer_id)
    if not customer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

    customer.role = new_role
    db.commit()
    return {"message": f"Role updated to {new_role} for {customer.email}"}