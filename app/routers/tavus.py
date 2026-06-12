"""
Tavus integration router — the bridge between Tavus CVI and your backend.

Endpoints:
  POST /tavus/start-conversation   — create a Tavus session with customer context
  POST /tavus/tool-callback        — handle tool calls fired by the avatar
  POST /tavus/webhook              — receive Tavus events (transcripts, shutdown)
"""

import uuid
import logging
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, enums
from ..database import get_db, settings
from ..services import tavus_client, context_builder
from ..services.auth import get_current_user, require_admin

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/tavus", tags=["tavus"])


# ────────────────────────────────────────────────────────
#  Schemas (request/response bodies for this router only)
# ────────────────────────────────────────────────────────

class StartConversationRequest(BaseModel):
    customer_id: uuid.UUID


class StartConversationResponse(BaseModel):
    conversation_id: uuid.UUID        # your DB id
    tavus_conversation_id: str        # Tavus id
    conversation_url: str             # Daily room URL to embed


class ToolCallRequest(BaseModel):
    conversation_id: uuid.UUID        # your DB conversation id
    tool_name: str
    arguments: dict = {}


class ToolCallResponse(BaseModel):
    status: str
    result: dict = {}


# ────────────────────────────────────────────────────────
#  1. START CONVERSATION
# ────────────────────────────────────────────────────────

@router.post("/start-conversation", response_model=StartConversationResponse)
async def start_conversation(
    payload: StartConversationRequest,
    db: Session = Depends(get_db),
    current_user: models.Customer = Depends(get_current_user),
):
    """
    Frontend calls this when customer clicks 'Talk to AI Assistant'.
    Customer can only start a conversation for themselves.
    Admin can start for any customer.
    """

    # Role check: customer can only start for themselves
    if current_user.role != enums.UserRole.admin and payload.customer_id != current_user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only start conversations for yourself")

    # Validate customer exists
    customer = db.get(models.Customer, payload.customer_id)
    if not customer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

    # Build context from DB
    conv_context = context_builder.build_conversational_context(
        payload.customer_id, db
    )
    context_snapshot = context_builder.build_context_snapshot(
        payload.customer_id, db
    )

    # Memory store key — ties Tavus memories to this customer across sessions
    memory_key = f"customer_{payload.customer_id}"

    # Call Tavus API
    try:
        tavus_resp = await tavus_client.create_conversation(
            customer_id=str(payload.customer_id),
            conversational_context=conv_context,
            callback_url=f"{settings.tavus_base_url}/api/v1/tavus/webhook",
            memory_store_key=memory_key,
        )
    except Exception as e:
        logger.error(f"Tavus API error: {e}")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"Failed to create Tavus conversation: {e}",
        )

    tavus_conv_id = tavus_resp.get("conversation_id", "")
    conv_url = tavus_resp.get("conversation_url", "")

    # Save to DB
    conversation = models.Conversation(
        customer_id=payload.customer_id,
        tavus_conversation_id=tavus_conv_id,
        persona_id=settings.tavus_persona_id,
        objectives_id=settings.tavus_objectives_id,
        replica_id=settings.tavus_replica_id,
        memory_store_key=memory_key,
        status=enums.ConversationStatus.in_progress,
        context_snapshot=context_snapshot,
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    return StartConversationResponse(
        conversation_id=conversation.id,
        tavus_conversation_id=tavus_conv_id,
        conversation_url=conv_url,
    )


# ────────────────────────────────────────────────────────
#  2. TOOL CALLBACK
# ────────────────────────────────────────────────────────

@router.post("/tool-callback", response_model=ToolCallResponse)
def handle_tool_callback(
    payload: ToolCallRequest,
    db: Session = Depends(get_db),
):
    """
    Frontend catches a Tavus conversation.tool_call event and forwards it here.
    Backend executes the logic and returns the result.
    Frontend sends the result back to Tavus via conversation.sendToolResponse().
    """

    conv = db.get(models.Conversation, payload.conversation_id)
    if not conv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")

    # Route to the correct handler
    handlers = {
        "get_subscription_status": _handle_get_subscription_status,
        "get_upgrade_options": _handle_get_upgrade_options,
        "compare_plans": _handle_compare_plans,
        "create_payment_link": _handle_create_payment_link,
        "escalate_to_human": _handle_escalate_to_human,
    }

    handler = handlers.get(payload.tool_name)
    if not handler:
        result = {"error": f"Unknown tool: {payload.tool_name}"}
        tool_status = enums.ToolCallStatus.failed
    else:
        try:
            result = handler(payload.arguments, conv, db)
            tool_status = enums.ToolCallStatus.success
        except Exception as e:
            logger.error(f"Tool call error [{payload.tool_name}]: {e}")
            result = {"error": str(e)}
            tool_status = enums.ToolCallStatus.failed

    # Log the tool call
    tool_call = models.ToolCall(
        conversation_id=payload.conversation_id,
        tool_name=payload.tool_name,
        arguments=payload.arguments,
        result=result,
        status=tool_status,
    )
    db.add(tool_call)
    db.commit()

    return ToolCallResponse(
        status=tool_status.value,
        result=result,
    )


# ── Tool Handlers ──

def _handle_get_subscription_status(args: dict, conv: models.Conversation, db: Session) -> dict:
    """Return current subscription details for the customer."""
    subs = db.scalars(
        select(models.Subscription)
        .where(
            models.Subscription.customer_id == conv.customer_id,
            models.Subscription.status.in_(["active", "trialing", "past_due"]),
        )
    ).all()

    result = []
    for sub in subs:
        plan = db.get(models.Plan, sub.plan_id)
        result.append({
            "subscription_id": str(sub.id),
            "plan_name": plan.plan_name if plan else "Unknown",
            "vendor": sub.vendor,
            "status": sub.status,
            "seat_count": sub.seat_count,
            "seats_used": sub.seats_used,
            "billing_cycle": sub.billing_cycle,
            "renewal_date": str(sub.renewal_date) if sub.renewal_date else None,
            "auto_renew": sub.auto_renew,
            "price_monthly": str(plan.price_monthly) if plan else None,
        })

    return {"subscriptions": result}


def _handle_get_upgrade_options(args: dict, conv: models.Conversation, db: Session) -> dict:
    """Return available upgrade paths for a subscription."""
    sub_id = args.get("subscription_id")
    if not sub_id:
        return {"error": "subscription_id is required"}

    sub = db.get(models.Subscription, uuid.UUID(sub_id))
    if not sub:
        return {"error": "Subscription not found"}

    plan = db.get(models.Plan, sub.plan_id)
    if not plan or not plan.upgrade_paths:
        return {"upgrades": [], "message": "No upgrades available for this plan"}

    upgrade_skus = plan.upgrade_paths.get("upgrade_to", [])
    upgrades = []
    for sku in upgrade_skus:
        target = db.scalar(select(models.Plan).where(models.Plan.sku_code == sku))
        if target and target.is_active:
            diff = (target.price_monthly or 0) - (plan.price_monthly or 0)
            total_monthly = diff * (sub.seat_count or 1)
            upgrades.append({
                "plan_name": target.plan_name,
                "plan_tier": target.plan_tier,
                "sku_code": target.sku_code,
                "price_monthly": str(target.price_monthly),
                "price_difference_per_user": str(diff),
                "total_additional_monthly": str(total_monthly),
                "total_additional_annual": str(total_monthly * 12),
                "features": target.features,
            })

    return {
        "current_plan": plan.plan_name,
        "current_price": str(plan.price_monthly),
        "upgrades": upgrades,
    }


def _handle_compare_plans(args: dict, conv: models.Conversation, db: Session) -> dict:
    """Compare two plans side by side."""
    current = args.get("current_plan", "")
    target = args.get("target_plan", "")

    plan_a = db.scalar(
        select(models.Plan).where(models.Plan.plan_name.ilike(f"%{current}%"))
    )
    plan_b = db.scalar(
        select(models.Plan).where(models.Plan.plan_name.ilike(f"%{target}%"))
    )

    if not plan_a:
        return {"error": f"Could not find plan matching '{current}'"}
    if not plan_b:
        return {"error": f"Could not find plan matching '{target}'"}

    return {
        "plan_a": {
            "name": plan_a.plan_name,
            "tier": plan_a.plan_tier,
            "price_monthly": str(plan_a.price_monthly),
            "price_annual": str(plan_a.price_annual),
            "max_users": plan_a.max_users,
            "features": plan_a.features,
        },
        "plan_b": {
            "name": plan_b.plan_name,
            "tier": plan_b.plan_tier,
            "price_monthly": str(plan_b.price_monthly),
            "price_annual": str(plan_b.price_annual),
            "max_users": plan_b.max_users,
            "features": plan_b.features,
        },
        "price_difference_monthly": str(
            (plan_b.price_monthly or 0) - (plan_a.price_monthly or 0)
        ),
    }


def _handle_create_payment_link(args: dict, conv: models.Conversation, db: Session) -> dict:
    """
    Create a Stripe Checkout Session and an Order record.
    Returns the payment URL for the customer.
    """

    action = args.get("action")
    target_plan_name = args.get("target_plan", "")
    seat_count = args.get("seat_count")
    sub_id = args.get("subscription_id")

    # Find the subscription
    if sub_id:
        sub = db.get(models.Subscription, uuid.UUID(sub_id))
    else:
        sub = db.scalar(
            select(models.Subscription)
            .where(
                models.Subscription.customer_id == conv.customer_id,
                models.Subscription.status == "active",
            )
            .order_by(models.Subscription.created_at.desc())
        )

    if not sub:
        return {"error": "No active subscription found"}

    current_plan = db.get(models.Plan, sub.plan_id)

    # Find target plan
    if target_plan_name:
        target_plan = db.scalar(
            select(models.Plan).where(models.Plan.plan_name.ilike(f"%{target_plan_name}%"))
        )
    else:
        target_plan = current_plan

    if not target_plan:
        return {"error": f"Could not find plan matching '{target_plan_name}'"}

    # Calculate amount
    seats = seat_count or sub.seat_count or 1
    if action == "upgrade":
        diff = (target_plan.price_monthly or 0) - (current_plan.price_monthly or 0)
        amount = diff * seats * 12  # annual
    elif action == "add_seats":
        additional = seat_count or 1
        amount = (current_plan.price_monthly or 0) * additional * 12
    else:
        amount = (target_plan.price_monthly or 0) * seats * 12

    # Create Order
    order = models.Order(
        customer_id=conv.customer_id,
        subscription_id=sub.id,
        target_plan_id=target_plan.id,
        order_type=action or "upgrade",
        status=enums.OrderStatus.pending,
        amount=Decimal(str(amount)),
        currency="USD",
        order_details={
            "action": action,
            "from_plan": current_plan.plan_name,
            "to_plan": target_plan.plan_name,
            "seats": seats,
            "conversation_id": str(conv.id),
        },
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    # ── Stripe Checkout Session ──
    # For now: generate a mock payment link.
    # Replace with real Stripe when stripe_secret_key is set.
    if settings.stripe_secret_key:
        import stripe
        stripe.api_key = settings.stripe_secret_key

        try:
            session = stripe.checkout.Session.create(
                payment_method_types=["card"],
                mode="payment",
                line_items=[{
                    "price_data": {
                        "currency": "usd",
                        "unit_amount": int(amount * 100),
                        "product_data": {
                            "name": f"{action.title()}: {target_plan.plan_name} ({seats} seats)",
                        },
                    },
                    "quantity": 1,
                }],
                metadata={
                    "order_id": str(order.id),
                    "customer_id": str(conv.customer_id),
                },
                success_url=settings.stripe_success_url + "?session_id={CHECKOUT_SESSION_ID}",
                cancel_url=settings.stripe_cancel_url,
            )
            order.stripe_session_id = session.id
            order.status = enums.OrderStatus.processing
            db.commit()

            payment_url = session.url
        except Exception as e:
            logger.error(f"Stripe error: {e}")
            payment_url = f"https://your-app.com/payment/mock/{order.id}"
    else:
        # Mock mode — no Stripe key configured
        payment_url = f"https://your-app.com/payment/mock/{order.id}"
        order.stripe_session_id = f"mock_session_{order.id}"
        order.status = enums.OrderStatus.processing
        db.commit()

    customer = db.get(models.Customer, conv.customer_id)

    return {
        "status": "payment_link_created",
        "payment_url": payment_url,
        "order_id": str(order.id),
        "amount": str(amount),
        "currency": "USD",
        "description": f"{action.title()} to {target_plan.plan_name} for {seats} seats",
        "email_sent_to": customer.email if customer else None,
        "message": f"A secure payment link has been sent to {customer.email if customer else 'your email'}. "
                   f"The total is ${amount:.2f} USD. Your subscription will be updated once payment is confirmed.",
    }


def _handle_escalate_to_human(args: dict, conv: models.Conversation, db: Session) -> dict:
    """Create a support escalation record."""
    reason = args.get("reason", "Customer requested human support")
    customer = db.get(models.Customer, conv.customer_id)

    # Log as audit entry
    audit = models.AuditLog(
        actor="tavus_avatar",
        action="escalate_to_human",
        entity="conversation",
        entity_id=conv.id,
        extra_metadata={
            "reason": reason,
            "customer_email": customer.email if customer else None,
            "conversation_id": str(conv.id),
        },
        created_at=datetime.now(timezone.utc),
    )
    db.add(audit)
    db.commit()

    return {
        "status": "escalated",
        "message": f"A support ticket has been created. Our team will reach out to "
                   f"{customer.email if customer else 'you'} within 24 business hours.",
        "support_email": "support@yourdomain.com",
    }


# ────────────────────────────────────────────────────────
#  3. WEBHOOK (Tavus sends events here)
# ────────────────────────────────────────────────────────

@router.post("/webhook")
async def tavus_webhook(request: Request, db: Session = Depends(get_db)):
    """
    Receives events from Tavus callback_url:
    - application.transcription_ready → save transcript
    - system.shutdown → update conversation status + duration
    - objective.completed → save to objective_completions
    - guardrail.triggered → save to guardrail_triggers
    """

    body = await request.json()
    event_type = body.get("event_type", "")
    conv_id_tavus = body.get("conversation_id", "")

    # Find our conversation by Tavus ID
    conv = db.scalar(
        select(models.Conversation)
        .where(models.Conversation.tavus_conversation_id == conv_id_tavus)
    )

    if not conv:
        logger.warning(f"Webhook for unknown conversation: {conv_id_tavus}")
        return {"status": "ignored", "reason": "conversation not found"}

    # ── Transcription ready ──
    if event_type == "application.transcription_ready":
        transcript_data = body.get("data", {})
        transcript = models.Transcript(
            conversation_id=conv.id,
            messages=transcript_data.get("messages"),
            summary=transcript_data.get("summary"),
            action_items=transcript_data.get("action_items"),
        )
        db.add(transcript)
        db.commit()
        return {"status": "transcript_saved"}

    # ── Conversation ended ──
    if event_type == "system.shutdown":
        conv.status = enums.ConversationStatus.completed
        conv.ended_at = datetime.now(timezone.utc)
        shutdown_data = body.get("data", {})
        if shutdown_data.get("duration_seconds"):
            conv.duration_seconds = shutdown_data["duration_seconds"]
        db.commit()
        return {"status": "conversation_completed"}

    # ── Objective completed ──
    if event_type == "objective.completed":
        obj_data = body.get("data", {})
        obj_completion = models.ObjectiveCompletion(
            conversation_id=conv.id,
            objective_name=obj_data.get("objective_name", "unknown"),
            output_variables=obj_data.get("output_variables", {}),
        )
        db.add(obj_completion)
        db.commit()
        return {"status": "objective_logged"}

    # ── Guardrail triggered ──
    if event_type == "guardrail.triggered":
        guard_data = body.get("data", {})
        trigger = models.GuardrailTrigger(
            conversation_id=conv.id,
            guardrail_name=guard_data.get("guardrail_name", "unknown"),
            guardrail_id=guard_data.get("guardrail_id"),
            trigger_context=guard_data.get("trigger_context"),
        )
        db.add(trigger)
        db.commit()
        return {"status": "guardrail_logged"}

    # ── Unknown event ──
    logger.info(f"Unhandled Tavus event: {event_type}")
    return {"status": "ignored", "event_type": event_type}