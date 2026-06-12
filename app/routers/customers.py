import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import models, schemas
from ..database import get_db

router = APIRouter()

# Customers

@router.post("/customers", response_model=schemas.CustomerRead, status_code=201, tags = ['customers'])
def create_customer(payload: schemas.CustomerCreate, db: Session = Depends(get_db)):
    customer = models.Customer(**payload.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer

@router.get("/customers", response_model=list[schemas.CustomerRead], tags=["customers"])
def list_customer(skip: int = 0 , limit: int = 100, db: Session = Depends(get_db)):
    return db.scalars(select(models.Customer).offset(skip).limit(limit)).all()

@router.get("/customers/{customer_id}", response_model=schemas.CustomerRead, tags=["customers"])
def get_customer(customer_id: uuid.UUID, db: Session = Depends(get_db)):
    customer = db.get(models.Customer, customer_id)
    if not customer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer Not Found")
    return customer

@router.get("/customers/{customer_id}/full", response_model=schemas.CustomerFullDetails, tags=["customers"])
def get_customer_full(customer_id: uuid.UUID, db : Session = Depends(get_db)):
    customer = db.get(models.Customer, customer_id)
    if not customer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer Not Found")
    return customer

@router.get("/customers/{customer_id}/dashboard", tags=["customers"])
def get_customer_dashboard(customer_id: uuid.UUID, db: Session = Depends(get_db)):

    customer = db.get(models.Customer, customer_id)
    if not customer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

    subscription = db.scalar(
        select(models.Subscription)
        .where(models.Subscription.customer_id == customer_id)
        .order_by(models.Subscription.created_at.desc())
    )

    plan = db.get(models.Plan, subscription.plan_id) if subscription else None

    conversations = db.scalars(
        select(models.Conversation)
        .where(models.Conversation.customer_id == customer_id)
    ).all()

    conv_data = []
    for conv in conversations:
        transcripts = db.scalars(
            select(models.Transcript)
            .where(models.Transcript.conversation_id == conv.id)
        ).all()

        tool_calls = db.scalars(
            select(models.ToolCall)
            .where(models.ToolCall.conversation_id == conv.id)
        ).all()

        conv_data.append({
            "conversation_id":       str(conv.id),
            "tavus_conversation_id": conv.tavus_conversation_id,
            "status":                conv.status,
            "started_at":            str(conv.started_at) if conv.started_at else None,
            "ended_at":              str(conv.ended_at) if conv.ended_at else None,
            "duration_seconds":      conv.duration_seconds,
            "transcripts": [
                {
                    "messages":     t.messages,
                    "summary":      t.summary,
                    "action_items": t.action_items,
                }
                for t in transcripts
            ],
            "tool_calls": [
                {
                    "tool_name": tc.tool_name,
                    "arguments": tc.arguments,
                    "result":    tc.result,
                    "status":    tc.status,
                }
                for tc in tool_calls
            ],
        })

    return {
        "customer_id":   str(customer.id),
        "customer_name": customer.name,
        "email":         customer.email,
        "company":       customer.company,
        "phone":         customer.phone,

        "plan": {
            "plan_name":     plan.plan_name     if plan else None,
            "plan_tier":     plan.plan_tier     if plan else None,
            "vendor":        plan.vendor        if plan else None,
            "sku_code":      plan.sku_code      if plan else None,
            "price_monthly": str(plan.price_monthly) if plan and plan.price_monthly else None,
            "price_annual":  str(plan.price_annual)  if plan and plan.price_annual  else None,
            "max_users":     plan.max_users     if plan else None,
            "features":      plan.features      if plan else None,
        },

        "subscription": {
            "status":        subscription.status        if subscription else None,
            "renewal_date":  str(subscription.renewal_date) if subscription and subscription.renewal_date else None,
            "billing_cycle": subscription.billing_cycle if subscription else None,
            "seat_count":    subscription.seat_count    if subscription else None,
            "seats_used":    subscription.seats_used    if subscription else None,
            "auto_renew":    subscription.auto_renew    if subscription else None,
        },

        "conversations": conv_data,
    }

@router.patch("/customers/{customer_id}",response_model=schemas.CustomerRead, tags=["customers"])
def update_customer(customer_id : uuid.UUID, payload: schemas.CustomerUpdate, db : Session = Depends(get_db)):
    customer = db.get(models.Customer,customer_id)
    if not customer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    for k,v in payload.model_dump(exclude_unset=True).items():
        setattr(customer,k,v)
    db.commit()
    db.refresh(customer)
    return customer

@router.delete("/customers/{customer_id}", status_code=204, tags=["customers"])
def delete_customers(customer_id: uuid.UUID, db: Session = Depends(get_db)):
    customer = db.get(models.Customer, customer_id)
    if not customer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer Not Found")
    db.delete(customer)
    db.commit()


# Plans

@router.post("/plans", response_model=schemas.PlanRead, status_code = 201, tags = ["plans"])
def create_plans(payload: schemas.PlanCreate, db: Session = Depends(get_db)):
    plan = models.Plan(**payload.model_dump())
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan

@router.get("/plans", response_model=list[schemas.PlanRead], tags=["plans"])
def list_plans(vendor: str | None = None, db: Session = Depends(get_db)):
    stmt = select(models.Plan)
    if vendor:
        stmt = stmt.where(models.Plan.vendor == vendor)
    return db.scalars(stmt).all()

@router.get("/plans/{plan_id}", response_model=schemas.PlanRead, tags=["plans"])
def get_plan(plan_id: uuid.UUID, db: Session = Depends(get_db)):
    plan = db.get(models.Plan,plan_id)
    if not plan:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plan Not Found")
    return plan

@router.patch("/plans/{plan_id}", response_model=schemas.PlanRead, tags=["plans"])
def update_plan(plan_id: uuid.UUID, payload: schemas.PlanUpdate, db: Session = Depends(get_db)):
    plan = db.get(models.Plan, plan_id)
    if not plan:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plan Not Found")
    for k,v in payload.model_dump(exclude_unset=True).items():
        setattr(plan,k,v)
    db.commit()
    db.refresh(plan)
    return plan

@router.delete("/plans/{plan_id}", status_code=204, tags=["plans"])
def delete_plan(plan_id: uuid.UUID,db: Session = Depends(get_db)):
    plan = db.get(models.Plan,plan_id)
    if not plan:
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Plan not Found")
    db.delete(plan)
    db.commit()