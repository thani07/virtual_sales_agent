from __future__ import annotations
import uuid
from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import (Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func, Enum as SAEnum)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base
from . import enums

def pg_enum(enum_cls, name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e], native_enum=True)

def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


class Customer(Base):
    __tablename__ = "customers"
    id:                       Mapped[uuid.UUID]                   = _uuid_pk()
    name:                     Mapped[str | None]                  = mapped_column(String)
    email:                    Mapped[str | None]                  = mapped_column(String, unique=True)
    company:                  Mapped[str | None]                  = mapped_column(String)
    phone:                    Mapped[str | None]                  = mapped_column(String)
    password_hash:            Mapped[str | None]                  = mapped_column(String)
    role:                     Mapped[enums.UserRole]              = mapped_column(pg_enum(enums.UserRole, "user_role"), default=enums.UserRole.customer)
    is_active:                Mapped[bool]                        = mapped_column(Boolean, default=True)
    last_login_at:            Mapped[datetime | None]             = mapped_column(DateTime(timezone=True))
    preferences:              Mapped[dict | None]                 = mapped_column(JSONB)
    updated_at:               Mapped[datetime]                    = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at:               Mapped[datetime]                    = mapped_column(DateTime(timezone=True), server_default=func.now())
    subscriptions:            Mapped[list[Subscription]]          = relationship(back_populates="customer", cascade="all, delete-orphan")
    orders:                   Mapped[list[Order]]                 = relationship(back_populates="customer", cascade="all, delete-orphan")
    conversations:            Mapped[list[Conversation]]          = relationship(back_populates="customer", cascade="all, delete-orphan")
    verification_challenges:  Mapped[list[VerificationChallenge]] = relationship(back_populates="customer", cascade="all, delete-orphan")


class Plan(Base):
    __tablename__ = "plans"
    id:              Mapped[uuid.UUID]          = _uuid_pk()
    vendor:          Mapped[enums.VendorName]   = mapped_column(pg_enum(enums.VendorName, "vendor_name"), nullable=False)
    plan_name:       Mapped[str]                = mapped_column(String, nullable=False)
    plan_tier:       Mapped[str | None]         = mapped_column(String)
    sku_code:        Mapped[str | None]         = mapped_column(String, unique=True)
    price_monthly:   Mapped[Decimal | None]     = mapped_column(Numeric(12, 2))
    price_annual:    Mapped[Decimal | None]     = mapped_column(Numeric(12, 2))
    max_users:       Mapped[int | None]         = mapped_column(Integer)
    features:        Mapped[dict | None]        = mapped_column(JSONB)
    upgrade_paths:   Mapped[dict | None]        = mapped_column(JSONB)
    is_active:       Mapped[bool]               = mapped_column(Boolean, default=True, nullable=False)
    updated_at:      Mapped[datetime]           = mapped_column(DateTime(timezone=True), server_default=func.now())
    subscriptions:   Mapped[list[Subscription]] = relationship(back_populates="plan")
    orders:          Mapped[list[Order]]        = relationship(back_populates="target_plan", foreign_keys="Order.target_plan_id")


class Subscription(Base):
    __tablename__ = "subscriptions"
    id:              Mapped[uuid.UUID]                  = _uuid_pk()
    customer_id:     Mapped[uuid.UUID]                  = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    plan_id:         Mapped[uuid.UUID]                  = mapped_column(ForeignKey("plans.id", ondelete="CASCADE"), nullable=False)
    vendor:          Mapped[enums.VendorName]           = mapped_column(pg_enum(enums.VendorName, "vendor_name"))
    status:          Mapped[enums.SubscriptionStatus]   = mapped_column(pg_enum(enums.SubscriptionStatus, "subscription_status"))
    seat_count:      Mapped[int | None]                 = mapped_column(Integer)
    seats_used:      Mapped[int | None]                 = mapped_column(Integer)
    billing_cycle:   Mapped[enums.BillingCycle | None]  = mapped_column(pg_enum(enums.BillingCycle, "billing_cycle"))
    renewal_date:    Mapped[date | None]                = mapped_column(Date)
    start_date:      Mapped[date | None]                = mapped_column(Date)
    auto_renew:      Mapped[bool | None]                = mapped_column(Boolean)
    created_at:      Mapped[datetime]                   = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:      Mapped[datetime]                   = mapped_column(DateTime(timezone=True), server_default=func.now())
    customer:        Mapped[Customer]                   = relationship(back_populates="subscriptions")
    plan:            Mapped[Plan]                       = relationship(back_populates="subscriptions")
    orders:          Mapped[list[Order]]                = relationship(back_populates="subscription", cascade="all, delete-orphan")


class Order(Base):
    __tablename__ = "orders"
    id:                    Mapped[uuid.UUID]               = _uuid_pk()
    customer_id:           Mapped[uuid.UUID]               = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    subscription_id:       Mapped[uuid.UUID]               = mapped_column(ForeignKey("subscriptions.id", ondelete="CASCADE"), nullable=False)
    target_plan_id:        Mapped[uuid.UUID]               = mapped_column(ForeignKey("plans.id", ondelete="RESTRICT"), nullable=False)
    order_type:            Mapped[enums.OrderType | None]  = mapped_column(pg_enum(enums.OrderType, "order_type"))
    status:                Mapped[enums.OrderStatus | None] = mapped_column(pg_enum(enums.OrderStatus, "order_status"))
    amount:                Mapped[Decimal | None]           = mapped_column(Numeric(14, 2))
    currency:              Mapped[str | None]               = mapped_column(String(3))
    stripe_session_id:     Mapped[str | None]               = mapped_column(String)
    stripe_payment_intent: Mapped[str | None]               = mapped_column(String)
    order_details:         Mapped[dict | None]              = mapped_column(JSONB)
    created_at:            Mapped[datetime]                 = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:            Mapped[datetime]                 = mapped_column(DateTime(timezone=True), server_default=func.now())
    customer:              Mapped[Customer]                 = relationship(back_populates="orders")
    subscription:          Mapped[Subscription]             = relationship(back_populates="orders")
    target_plan:           Mapped[Plan]                     = relationship(back_populates="orders", foreign_keys=[target_plan_id])
    payments:              Mapped[list[Payment]]            = relationship(back_populates="order", cascade="all, delete-orphan")


class Payment(Base):
    __tablename__ = "payments"
    id:                Mapped[uuid.UUID]                   = _uuid_pk()
    order_id:          Mapped[uuid.UUID]                   = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    stripe_payment_id: Mapped[str | None]                  = mapped_column(String)
    status:            Mapped[enums.PaymentStatus | None]  = mapped_column(pg_enum(enums.PaymentStatus, "payment_status"))
    amount:            Mapped[Decimal | None]              = mapped_column(Numeric(14, 2))
    currency:          Mapped[str | None]                  = mapped_column(String(3))
    payment_method:    Mapped[str | None]                  = mapped_column(String)
    receipt_url:       Mapped[str | None]                  = mapped_column(Text)
    paid_at:           Mapped[datetime | None]             = mapped_column(DateTime(timezone=True))
    created_at:        Mapped[datetime]                    = mapped_column(DateTime(timezone=True), server_default=func.now())
    order:             Mapped[Order]                       = relationship(back_populates="payments")


class Conversation(Base):
    __tablename__ = "conversations"
    id:                    Mapped[uuid.UUID]                        = _uuid_pk()
    customer_id:           Mapped[uuid.UUID]                        = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    tavus_conversation_id: Mapped[str | None]                       = mapped_column(String)
    persona_id:            Mapped[str | None]                       = mapped_column(String)
    objectives_id:         Mapped[str | None]                       = mapped_column(String)           # NEW
    replica_id:            Mapped[str | None]                       = mapped_column(String)           # NEW
    memory_store_key:      Mapped[str | None]                       = mapped_column(String(255))      # NEW
    status:                Mapped[enums.ConversationStatus | None]  = mapped_column(pg_enum(enums.ConversationStatus, "conversation_status"))
    duration_seconds:      Mapped[int | None]                       = mapped_column(Integer)
    context_snapshot:      Mapped[dict | None]                      = mapped_column(JSONB)
    started_at:            Mapped[datetime]                         = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at:              Mapped[datetime | None]                  = mapped_column(DateTime(timezone=True))
    customer:              Mapped[Customer]                         = relationship(back_populates="conversations")
    transcripts:           Mapped[list[Transcript]]                 = relationship(back_populates="conversation", cascade="all, delete-orphan")
    tool_calls:            Mapped[list[ToolCall]]                   = relationship(back_populates="conversation", cascade="all, delete-orphan")
    objective_completions: Mapped[list[ObjectiveCompletion]]        = relationship(back_populates="conversation", cascade="all, delete-orphan")  # NEW
    guardrail_triggers:    Mapped[list[GuardrailTrigger]]           = relationship(back_populates="conversation", cascade="all, delete-orphan")  # NEW


class Transcript(Base):
    __tablename__ = "transcripts"
    id:              Mapped[uuid.UUID]   = _uuid_pk()
    conversation_id: Mapped[uuid.UUID]   = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    messages:        Mapped[dict | None] = mapped_column(JSONB)
    summary:         Mapped[str | None]  = mapped_column(Text)
    action_items:    Mapped[dict | None] = mapped_column(JSONB)
    created_at:      Mapped[datetime]    = mapped_column(DateTime(timezone=True), server_default=func.now())
    conversation:    Mapped[Conversation] = relationship(back_populates="transcripts")


class ToolCall(Base):
    __tablename__ = "tool_calls"
    id:              Mapped[uuid.UUID]                   = _uuid_pk()
    conversation_id: Mapped[uuid.UUID]                   = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    tool_name:       Mapped[str | None]                  = mapped_column(String)
    arguments:       Mapped[dict | None]                 = mapped_column(JSONB)
    result:          Mapped[dict | None]                 = mapped_column(JSONB)
    status:          Mapped[enums.ToolCallStatus | None] = mapped_column(pg_enum(enums.ToolCallStatus, "tool_call_status"))
    called_at:       Mapped[datetime]                    = mapped_column(DateTime(timezone=True), server_default=func.now())
    conversation:    Mapped[Conversation]                = relationship(back_populates="tool_calls")


# ──────────────────── NEW TABLES ────────────────────

class ObjectiveCompletion(Base):
    __tablename__ = "objective_completions"
    id:               Mapped[uuid.UUID]   = _uuid_pk()
    conversation_id:  Mapped[uuid.UUID]   = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    objective_name:   Mapped[str]         = mapped_column(String(100), nullable=False)
    output_variables: Mapped[dict | None] = mapped_column(JSONB, default=dict)
    completed_at:     Mapped[datetime]    = mapped_column(DateTime(timezone=True), server_default=func.now())
    conversation:     Mapped[Conversation] = relationship(back_populates="objective_completions")


class GuardrailTrigger(Base):
    __tablename__ = "guardrail_triggers"
    id:              Mapped[uuid.UUID]    = _uuid_pk()
    conversation_id: Mapped[uuid.UUID]    = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    guardrail_name:  Mapped[str]          = mapped_column(String(100), nullable=False)
    guardrail_id:    Mapped[str | None]   = mapped_column(String(50))
    trigger_context: Mapped[str | None]   = mapped_column(Text)
    triggered_at:    Mapped[datetime]     = mapped_column(DateTime(timezone=True), server_default=func.now())
    conversation:    Mapped[Conversation] = relationship(back_populates="guardrail_triggers")


# ──────────────────── EXISTING TABLES (unchanged) ────────────────────

class VerificationChallenge(Base):
    __tablename__ = "verification_challenge"
    id:          Mapped[uuid.UUID]          = _uuid_pk()
    customer_id: Mapped[uuid.UUID]          = mapped_column(ForeignKey('customers.id', ondelete="CASCADE"), nullable=False)
    channel:     Mapped[str | None]         = mapped_column(String)
    code_hash:   Mapped[str | None]         = mapped_column(String)
    expires_at:  Mapped[datetime]           = mapped_column(DateTime(timezone=True), nullable=False)
    attempts:    Mapped[int | None]         = mapped_column(Integer)
    verified_at: Mapped[datetime | None]    = mapped_column(DateTime(timezone=True))
    customer:    Mapped[Customer]           = relationship(back_populates="verification_challenges")


class AuditLog(Base):
    __tablename__ = "audit_log"
    id:             Mapped[uuid.UUID]    = _uuid_pk()
    actor:          Mapped[str | None]   = mapped_column(String)
    action:         Mapped[str | None]   = mapped_column(String)
    entity:         Mapped[str | None]   = mapped_column(String)
    entity_id:      Mapped[uuid.UUID]    = mapped_column(PGUUID(as_uuid=True))
    extra_metadata: Mapped[dict | None]  = mapped_column("metadata", JSONB)
    created_at:     Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=False)