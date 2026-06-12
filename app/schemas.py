from __future__ import annotations
import uuid
from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field
from . import enums

ORM = ConfigDict(from_attributes=True)


# ── Customer ──

class CustomerBase(BaseModel):
    name:        str | None = None
    email:       str | None = None
    company:     str | None = None
    phone:       str | None = None
    preferences: dict | None = None

class CustomerCreate(CustomerBase):
    pass

class CustomerUpdate(CustomerBase):
    pass

class CustomerRead(CustomerBase):
    model_config = ORM
    id:         uuid.UUID
    created_at: datetime
    updated_at: datetime

class CustomerFullDetails(CustomerBase):
    model_config = ORM
    id:            uuid.UUID
    name:          str | None
    email:         str | None
    company:       str | None
    phone:         str | None
    subscriptions: list[SubscriptionRead] = []
    orders:        list[OrderRead] = []
    conversations: list[ConversationRead] = []


# ── Plan ──

class PlanBase(BaseModel):
    vendor:        enums.VendorName
    plan_name:     str
    plan_tier:     str | None = None
    sku_code:      str | None = None
    price_monthly: Decimal | None = None
    price_annual:  Decimal | None = None
    max_users:     int | None = None
    features:      dict | None = None
    upgrade_paths: dict | None = None
    is_active:     bool = True

class PlanCreate(PlanBase):
    pass

class PlanUpdate(PlanBase):
    plan_name:     str | None = None
    plan_tier:     str | None = None
    price_monthly: Decimal | None = None
    price_annual:  Decimal | None = None
    max_users:     int | None = None
    features:      dict | None = None
    upgrade_paths: dict | None = None
    is_active:     bool | None = None

class PlanRead(PlanBase):
    model_config = ORM
    id:         uuid.UUID
    updated_at: datetime


# ── Subscription ──

class SubscriptionBase(BaseModel):
    vendor:        enums.VendorName | None = None
    status:        enums.SubscriptionStatus | None = None
    seat_count:    int | None = None
    seats_used:    int | None = None
    billing_cycle: enums.BillingCycle | None = None
    renewal_date:  date | None = None
    start_date:    date | None = None
    auto_renew:    bool | None = None
    model_config = ConfigDict(populate_by_name=True)

class SubscriptionCreate(SubscriptionBase):
    customer_id: uuid.UUID
    plan_id:     uuid.UUID

class SubscriptionUpdate(SubscriptionBase):
    pass

class SubscriptionRead(SubscriptionBase):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
    id:          uuid.UUID
    customer_id: uuid.UUID
    plan_id:     uuid.UUID
    created_at:  datetime
    updated_at:  datetime


# ── Order ──

class OrderBase(BaseModel):
    order_type:            enums.OrderType | None = None
    status:                enums.OrderStatus | None = None
    amount:                Decimal | None = None
    currency:              str | None = None
    stripe_session_id:     str | None = None
    stripe_payment_intent: str | None = None
    order_details:         dict | None = None

class OrderCreate(OrderBase):
    customer_id:     uuid.UUID
    subscription_id: uuid.UUID
    target_plan_id:  uuid.UUID

class OrderUpdate(OrderBase):
    pass

class OrderRead(OrderBase):
    model_config = ORM
    id:              uuid.UUID
    customer_id:     uuid.UUID
    subscription_id: uuid.UUID
    target_plan_id:  uuid.UUID
    created_at:      datetime
    updated_at:      datetime


# ── Payment ──

class PaymentBase(BaseModel):
    stripe_payment_id: str | None = None
    status:            enums.PaymentStatus | None = None
    amount:            Decimal | None = None
    currency:          str | None = None
    payment_method:    str | None = None
    receipt_url:       str | None = None
    paid_at:           datetime | None = None

class PaymentCreate(PaymentBase):
    order_id: uuid.UUID

class PaymentUpdate(PaymentBase):
    pass

class PaymentRead(PaymentBase):
    model_config = ORM
    id:         uuid.UUID
    order_id:   uuid.UUID
    created_at: datetime


# ── Conversation (updated) ──

class ConversationBase(BaseModel):
    tavus_conversation_id: str | None = None
    persona_id:            str | None = None
    objectives_id:         str | None = None        # NEW
    replica_id:            str | None = None         # NEW
    memory_store_key:      str | None = None         # NEW
    status:                enums.ConversationStatus | None = None
    duration_seconds:      int | None = None
    context_snapshot:      dict | None = None
    started_at:            datetime | None = None
    ended_at:              datetime | None = None

class ConversationCreate(ConversationBase):
    customer_id: uuid.UUID

class ConversationUpdate(ConversationBase):
    pass

class ConversationRead(ConversationBase):
    model_config = ORM
    id:          uuid.UUID
    customer_id: uuid.UUID


# ── Transcript ──

class TranscriptBase(BaseModel):
    messages:     dict | None = None
    summary:      str | None = None
    action_items: dict | None = None

class TranscriptCreate(TranscriptBase):
    conversation_id: uuid.UUID

class TranscriptUpdate(TranscriptBase):
    pass

class TranscriptRead(TranscriptBase):
    model_config = ORM
    id:              uuid.UUID
    conversation_id: uuid.UUID
    created_at:      datetime


# ── ToolCall ──

class ToolCallBase(BaseModel):
    tool_name:  str | None = None
    arguments:  dict | None = None
    result:     dict | None = None
    status:     enums.ToolCallStatus | None = None

class ToolCallCreate(ToolCallBase):
    conversation_id: uuid.UUID

class ToolCallUpdate(ToolCallBase):
    pass

class ToolCallRead(ToolCallBase):
    model_config = ORM
    id:              uuid.UUID
    conversation_id: uuid.UUID
    called_at:       datetime


# ── ObjectiveCompletion (NEW) ──

class ObjectiveCompletionBase(BaseModel):
    objective_name:   str
    output_variables: dict | None = None

class ObjectiveCompletionCreate(ObjectiveCompletionBase):
    conversation_id: uuid.UUID

class ObjectiveCompletionRead(ObjectiveCompletionBase):
    model_config = ORM
    id:              uuid.UUID
    conversation_id: uuid.UUID
    completed_at:    datetime


# ── GuardrailTrigger (NEW) ──

class GuardrailTriggerBase(BaseModel):
    guardrail_name:  str
    guardrail_id:    str | None = None
    trigger_context: str | None = None

class GuardrailTriggerCreate(GuardrailTriggerBase):
    conversation_id: uuid.UUID

class GuardrailTriggerRead(GuardrailTriggerBase):
    model_config = ORM
    id:              uuid.UUID
    conversation_id: uuid.UUID
    triggered_at:    datetime


# ── VerificationChallenge ──

class VerificationCallBase(BaseModel):
    channel:     str | None = None
    code_hash:   str | None = None
    expires_at:  datetime | None = None
    attempts:    int | None = None
    verified_at: datetime | None = None

class VerificationCallCreate(VerificationCallBase):
    customer_id: uuid.UUID

class VerificationCallUpdate(VerificationCallBase):
    pass

class VerificationCallRead(VerificationCallBase):
    model_config = ORM
    id:          uuid.UUID
    customer_id: uuid.UUID


# ── AuditLog ──

class AuditLogBase(BaseModel):
    actor:          str | None = None
    action:         str | None = None
    entity:         str | None = None
    entity_id:      uuid.UUID | None = None
    extra_metadata: dict | None = Field(None, alias="metadata")
    model_config = ConfigDict(populate_by_name=True)

class AuditLogCreate(AuditLogBase):
    pass

class AuditLogUpdate(AuditLogBase):
    pass

class AuditLogRead(AuditLogBase):
    model_config = ORM
    id:         uuid.UUID
    created_at: datetime | None


# ── Dashboard ──

class CustomerDashboard(BaseModel):
    customer_id:   uuid.UUID
    customer_name: str | None
    email:         str | None
    company:       str | None
    plan:          dict | None
    subscription:  dict | None
    conversations: list[dict] = []