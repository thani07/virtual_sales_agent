"""
Protected dashboard endpoints — role-based access.

Customer role: sees only their own data.
Admin role: sees all customer data, recordings, transcripts.
"""

import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, enums
from ..database import get_db
from ..services.auth import get_current_user, require_admin

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


# ────────────────────────────────────────────────────────
#  CUSTOMER VIEW — own data only
# ────────────────────────────────────────────────────────

@router.get("/my-subscriptions")
def my_subscriptions(
    current_user: models.Customer = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Customer sees their own subscriptions with plan details."""
    subs = db.scalars(
        select(models.Subscription)
        .where(models.Subscription.customer_id == current_user.id)
    ).all()

    result = []
    for sub in subs:
        plan = db.get(models.Plan, sub.plan_id)
        result.append({
            "subscription_id": str(sub.id),
            "vendor": sub.vendor,
            "plan_name": plan.plan_name if plan else None,
            "plan_tier": plan.plan_tier if plan else None,
            "price_monthly": str(plan.price_monthly) if plan else None,
            "price_annual": str(plan.price_annual) if plan else None,
            "features": plan.features if plan else None,
            "status": sub.status,
            "seat_count": sub.seat_count,
            "seats_used": sub.seats_used,
            "seats_available": (sub.seat_count or 0) - (sub.seats_used or 0),
            "billing_cycle": sub.billing_cycle,
            "renewal_date": str(sub.renewal_date) if sub.renewal_date else None,
            "start_date": str(sub.start_date) if sub.start_date else None,
            "auto_renew": sub.auto_renew,
        })

    return {
        "customer_id": str(current_user.id),
        "name": current_user.name,
        "company": current_user.company,
        "subscriptions": result,
    }


@router.get("/my-orders")
def my_orders(
    current_user: models.Customer = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Customer sees their own order history."""
    orders = db.scalars(
        select(models.Order)
        .where(models.Order.customer_id == current_user.id)
        .order_by(models.Order.created_at.desc())
    ).all()

    result = []
    for order in orders:
        plan = db.get(models.Plan, order.target_plan_id)
        payments = db.scalars(
            select(models.Payment).where(models.Payment.order_id == order.id)
        ).all()

        result.append({
            "order_id": str(order.id),
            "order_type": order.order_type,
            "status": order.status,
            "amount": str(order.amount) if order.amount else None,
            "currency": order.currency,
            "target_plan": plan.plan_name if plan else None,
            "order_details": order.order_details,
            "created_at": str(order.created_at),
            "payments": [
                {
                    "status": p.status,
                    "amount": str(p.amount),
                    "payment_method": p.payment_method,
                    "paid_at": str(p.paid_at) if p.paid_at else None,
                    "receipt_url": p.receipt_url,
                }
                for p in payments
            ],
        })

    return {"orders": result}


@router.get("/my-conversations")
def my_conversations(
    current_user: models.Customer = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Customer sees their own conversation history with transcripts."""
    convs = db.scalars(
        select(models.Conversation)
        .where(models.Conversation.customer_id == current_user.id)
        .order_by(models.Conversation.started_at.desc())
    ).all()

    result = []
    for conv in convs:
        transcripts = db.scalars(
            select(models.Transcript)
            .where(models.Transcript.conversation_id == conv.id)
        ).all()

        result.append({
            "conversation_id": str(conv.id),
            "tavus_conversation_id": conv.tavus_conversation_id,
            "status": conv.status,
            "started_at": str(conv.started_at) if conv.started_at else None,
            "ended_at": str(conv.ended_at) if conv.ended_at else None,
            "duration_seconds": conv.duration_seconds,
            "transcripts": [
                {
                    "transcript_id": str(t.id),
                    "messages": t.messages,
                    "summary": t.summary,
                    "action_items": t.action_items,
                    "created_at": str(t.created_at),
                }
                for t in transcripts
            ],
        })

    return {"conversations": result}


@router.get("/my-conversations/{conv_id}/transcript")
def my_conversation_transcript(
    conv_id: uuid.UUID,
    current_user: models.Customer = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Customer views transcript for a specific conversation they own."""
    conv = db.get(models.Conversation, conv_id)
    if not conv or conv.customer_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")

    transcripts = db.scalars(
        select(models.Transcript)
        .where(models.Transcript.conversation_id == conv_id)
    ).all()

    tool_calls = db.scalars(
        select(models.ToolCall)
        .where(models.ToolCall.conversation_id == conv_id)
        .order_by(models.ToolCall.called_at)
    ).all()

    return {
        "conversation_id": str(conv.id),
        "status": conv.status,
        "started_at": str(conv.started_at),
        "ended_at": str(conv.ended_at) if conv.ended_at else None,
        "duration_seconds": conv.duration_seconds,
        "transcripts": [
            {
                "messages": t.messages,
                "summary": t.summary,
                "action_items": t.action_items,
            }
            for t in transcripts
        ],
        "tool_calls": [
            {
                "tool_name": tc.tool_name,
                "status": tc.status,
                "called_at": str(tc.called_at),
            }
            for tc in tool_calls
        ],
    }


# ────────────────────────────────────────────────────────
#  ADMIN VIEW — all data
# ────────────────────────────────────────────────────────

@router.get("/admin/customers")
def admin_list_customers(
    skip: int = 0,
    limit: int = 50,
    admin: models.Customer = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin sees all customers with their subscription summary."""
    customers = db.scalars(
        select(models.Customer).offset(skip).limit(limit)
    ).all()

    result = []
    for c in customers:
        subs = db.scalars(
            select(models.Subscription)
            .where(models.Subscription.customer_id == c.id)
        ).all()

        conv_count = db.scalar(
            select(models.Conversation.id)
            .where(models.Conversation.customer_id == c.id)
        )

        result.append({
            "customer_id": str(c.id),
            "name": c.name,
            "email": c.email,
            "company": c.company,
            "role": c.role,
            "is_active": c.is_active,
            "last_login_at": str(c.last_login_at) if c.last_login_at else None,
            "subscription_count": len(subs),
            "subscriptions": [
                {
                    "plan_name": db.get(models.Plan, s.plan_id).plan_name if db.get(models.Plan, s.plan_id) else None,
                    "vendor": s.vendor,
                    "status": s.status,
                    "seat_count": s.seat_count,
                    "renewal_date": str(s.renewal_date) if s.renewal_date else None,
                }
                for s in subs
            ],
        })

    return {"customers": result, "total": len(result)}


@router.get("/admin/customers/{customer_id}/full")
def admin_customer_full(
    customer_id: uuid.UUID,
    admin: models.Customer = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin sees full customer details — subscriptions, orders, conversations, transcripts, tool calls."""
    customer = db.get(models.Customer, customer_id)
    if not customer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

    subs = db.scalars(
        select(models.Subscription).where(models.Subscription.customer_id == customer_id)
    ).all()

    orders = db.scalars(
        select(models.Order).where(models.Order.customer_id == customer_id).order_by(models.Order.created_at.desc())
    ).all()

    convs = db.scalars(
        select(models.Conversation).where(models.Conversation.customer_id == customer_id).order_by(models.Conversation.started_at.desc())
    ).all()

    conv_data = []
    for conv in convs:
        transcripts = db.scalars(
            select(models.Transcript).where(models.Transcript.conversation_id == conv.id)
        ).all()

        tool_calls = db.scalars(
            select(models.ToolCall).where(models.ToolCall.conversation_id == conv.id).order_by(models.ToolCall.called_at)
        ).all()

        obj_completions = db.scalars(
            select(models.ObjectiveCompletion).where(models.ObjectiveCompletion.conversation_id == conv.id).order_by(models.ObjectiveCompletion.completed_at)
        ).all()

        guard_triggers = db.scalars(
            select(models.GuardrailTrigger).where(models.GuardrailTrigger.conversation_id == conv.id)
        ).all()

        conv_data.append({
            "conversation_id": str(conv.id),
            "tavus_conversation_id": conv.tavus_conversation_id,
            "persona_id": conv.persona_id,
            "status": conv.status,
            "started_at": str(conv.started_at),
            "ended_at": str(conv.ended_at) if conv.ended_at else None,
            "duration_seconds": conv.duration_seconds,
            "context_snapshot": conv.context_snapshot,
            "transcripts": [
                {"messages": t.messages, "summary": t.summary, "action_items": t.action_items}
                for t in transcripts
            ],
            "tool_calls": [
                {"tool_name": tc.tool_name, "arguments": tc.arguments, "result": tc.result, "status": tc.status, "called_at": str(tc.called_at)}
                for tc in tool_calls
            ],
            "objectives_completed": [
                {"name": o.objective_name, "output_variables": o.output_variables, "completed_at": str(o.completed_at)}
                for o in obj_completions
            ],
            "guardrails_triggered": [
                {"name": g.guardrail_name, "context": g.trigger_context, "triggered_at": str(g.triggered_at)}
                for g in guard_triggers
            ],
        })

    return {
        "customer": {
            "id": str(customer.id),
            "name": customer.name,
            "email": customer.email,
            "company": customer.company,
            "phone": customer.phone,
            "role": customer.role,
            "is_active": customer.is_active,
            "last_login_at": str(customer.last_login_at) if customer.last_login_at else None,
        },
        "subscriptions": [
            {
                "id": str(s.id), "vendor": s.vendor, "status": s.status,
                "plan_name": db.get(models.Plan, s.plan_id).plan_name if db.get(models.Plan, s.plan_id) else None,
                "seat_count": s.seat_count, "seats_used": s.seats_used,
                "billing_cycle": s.billing_cycle,
                "renewal_date": str(s.renewal_date) if s.renewal_date else None,
                "auto_renew": s.auto_renew,
            }
            for s in subs
        ],
        "orders": [
            {
                "id": str(o.id), "order_type": o.order_type, "status": o.status,
                "amount": str(o.amount), "currency": o.currency,
                "created_at": str(o.created_at),
            }
            for o in orders
        ],
        "conversations": conv_data,
    }


@router.get("/admin/conversations")
def admin_list_conversations(
    skip: int = 0,
    limit: int = 50,
    admin: models.Customer = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin sees all conversations across all customers."""
    convs = db.scalars(
        select(models.Conversation)
        .order_by(models.Conversation.started_at.desc())
        .offset(skip).limit(limit)
    ).all()

    result = []
    for conv in convs:
        customer = db.get(models.Customer, conv.customer_id)
        result.append({
            "conversation_id": str(conv.id),
            "tavus_conversation_id": conv.tavus_conversation_id,
            "customer_name": customer.name if customer else None,
            "customer_email": customer.email if customer else None,
            "status": conv.status,
            "started_at": str(conv.started_at),
            "ended_at": str(conv.ended_at) if conv.ended_at else None,
            "duration_seconds": conv.duration_seconds,
        })

    return {"conversations": result}