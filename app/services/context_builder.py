"""
Builds the conversational_context string that gets injected into every Tavus session.
This is what the avatar uses to greet the customer by name and know their subscriptions.
"""

from sqlalchemy.orm import Session
from sqlalchemy import select
from .. import models


def build_conversational_context(customer_id, db: Session) -> str:
    """
    Fetch customer + subscriptions + plans from DB and build
    a natural-language context string for the Tavus avatar.
    """

    customer = db.get(models.Customer, customer_id)
    if not customer:
        raise ValueError(f"Customer {customer_id} not found")

    # Fetch active subscriptions with plan details
    subs = db.scalars(
        select(models.Subscription)
        .where(
            models.Subscription.customer_id == customer_id,
            models.Subscription.status.in_(["active", "trialing", "past_due"]),
        )
    ).all()

    # Build customer section
    lines = [
        f"Customer Name: {customer.name}.",
        f"Company: {customer.company or 'N/A'}.",
        f"Email: {customer.email}.",
        f"Customer ID: {customer.id}.",
    ]

    if customer.preferences:
        prefs = customer.preferences
        if prefs.get("timezone"):
            lines.append(f"Timezone: {prefs['timezone']}.")
        if prefs.get("contact_method"):
            lines.append(f"Preferred contact: {prefs['contact_method']}.")

    # Build subscription sections
    if not subs:
        lines.append("This customer has no active subscriptions.")
    else:
        lines.append("")
        for i, sub in enumerate(subs, 1):
            plan = db.get(models.Plan, sub.plan_id)
            plan_name = plan.plan_name if plan else "Unknown Plan"
            price = plan.price_monthly if plan else 0

            lines.append(f"Subscription {i}: {plan_name}.")
            lines.append(f"  Subscription ID: {sub.id}.")
            lines.append(f"  Vendor: {sub.vendor}.")
            lines.append(f"  Status: {sub.status}.")
            lines.append(f"  Seats: {sub.seat_count} total, {sub.seats_used} used, {(sub.seat_count or 0) - (sub.seats_used or 0)} unused.")
            lines.append(f"  Billing: {sub.billing_cycle}.")
            lines.append(f"  Price: {price} USD per user per month.")
            lines.append(f"  Renewal date: {sub.renewal_date}.")
            lines.append(f"  Auto-renew: {'ON' if sub.auto_renew else 'OFF'}.")

            # Add upgrade options from plan
            if plan and plan.upgrade_paths:
                upgrade_to = plan.upgrade_paths.get("upgrade_to", [])
                if upgrade_to:
                    # Fetch target plan names and prices
                    upgrade_details = []
                    for sku in upgrade_to:
                        target = db.scalar(
                            select(models.Plan).where(models.Plan.sku_code == sku)
                        )
                        if target:
                            diff = (target.price_monthly or 0) - (price or 0)
                            upgrade_details.append(
                                f"{target.plan_name} at {target.price_monthly} USD/user/month "
                                f"(+{diff:.2f} USD more per user)"
                            )
                    if upgrade_details:
                        lines.append(f"  Available upgrades: {'; '.join(upgrade_details)}.")

            lines.append("")

    return "\n".join(lines)


def build_context_snapshot(customer_id, db: Session) -> dict:
    """
    Build a JSON snapshot of customer data for storing in the conversations table.
    This preserves exactly what the avatar knew during the session.
    """
    customer = db.get(models.Customer, customer_id)
    if not customer:
        return {}

    subs = db.scalars(
        select(models.Subscription)
        .where(
            models.Subscription.customer_id == customer_id,
            models.Subscription.status.in_(["active", "trialing", "past_due"]),
        )
    ).all()

    sub_data = []
    for sub in subs:
        plan = db.get(models.Plan, sub.plan_id)
        sub_data.append({
            "subscription_id": str(sub.id),
            "plan_name": plan.plan_name if plan else None,
            "plan_tier": plan.plan_tier if plan else None,
            "sku_code": plan.sku_code if plan else None,
            "vendor": sub.vendor,
            "status": sub.status,
            "seat_count": sub.seat_count,
            "seats_used": sub.seats_used,
            "billing_cycle": sub.billing_cycle,
            "renewal_date": str(sub.renewal_date) if sub.renewal_date else None,
            "auto_renew": sub.auto_renew,
            "price_monthly": str(plan.price_monthly) if plan else None,
        })

    return {
        "customer_id": str(customer.id),
        "name": customer.name,
        "email": customer.email,
        "company": customer.company,
        "subscriptions": sub_data,
    }