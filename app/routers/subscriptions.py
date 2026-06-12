import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import models, schemas, enums
from ..database import get_db

router = APIRouter()

# Subscription

@router.post("/subscription", response_model=schemas.SubscriptionRead, tags=["subscriptions"])
def create_subscription(payload:schemas.SubscriptionCreate, db: Session = Depends(get_db)):
    if not db.get(models.Customer, payload.customer_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Customer Not Found")
    if not db.get(models.Plan, payload.plan_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Plan Not Found")
    data = payload.model_dump(by_alias = False)
    sub = models.Subscription(**data)
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub

@router.get("/subscriptions", response_model=list[schemas.SubscriptionRead], tags=["subscriptions"])
def list_subscriptions(customer_id: uuid.UUID | None, vendor: str | None, status_filter: str | None, db: Session = Depends(get_db)):
    stmt = select(models.Subscription)
    if customer_id:
        stmt = stmt.where(models.Subscription.customer_id == customer_id)
    if vendor:
        stmt = stmt.where(models.Subscription.vendor == vendor)
    if status_filter:
        stmt = stmt.where(models.Subscription.status == status_filter)
    return db.scalars(stmt).all()

@router.get("/subscriptions/{sub_id}", response_model=schemas.SubscriptionRead, tags=["subscriptions"])
def get_subscription(sub_id: uuid.UUID, db: Session = Depends(get_db)):
    sub = db.get(models.Subscription, sub_id)
    if not sub:
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Subscription Not Found")
    return sub

@router.patch("/subscriptions/{sub_id}",response_model=schemas.SubscriptionRead, tags = ["subscriptions"])
def update_subscription(sub_id: uuid.UUID, payload: schemas.SubscriptionUpdate, db: Session = Depends(get_db)):
    sub = db.get(models.Subscription, sub_id)
    if not sub:
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Subscription Not Found")
    for k,v in payload.model_dump(exclude_unset=False).items():
        setattr(sub,k,v)
    db.commit()
    db.refresh(sub)
    return sub

@router.patch("/subscriptions/{sub_id}/status", tags = ["subscriptions"])
def update_subscription_status(sub_id: uuid.UUID,new_status: enums.SubscriptionStatus, db: Session = Depends(get_db)):
    sub = db.get(models.Subscription, sub_id)
    if not sub:
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Subscription Not Found")
    sub.status = new_status
    db.commit()
    return f"Subscription Status changed to {new_status}"

@router.delete("/subscriptions/{sub_id}",status_code=204,tags=["subscriptions"])
def delete_subscription(sub_id: uuid.UUID, db: Session = Depends(get_db)):
    sub = db.get(models.Subscription,sub_id)
    if not sub:
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Subscription Not Found")
    db.delete(sub)
    db.commit()
    

# Orders

@router.post("/orders", response_model=schemas.OrderRead, status_code = 201, tags=["orders"])
def create_order(payload:schemas.OrderCreate, db: Session = Depends(get_db)):
    if not db.get(models.Customer, payload.customer_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Customer Not Found")
    if not db.get(models.Plan, payload.target_plan_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Plan Not Found")
    if not db.get(models.Subscription, payload.subscription_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Subscription Not Found")
    order = models.Order(**payload.model_dump())
    db.add(order)
    db.commit()
    db.refresh(order)
    return order

@router.get("/orders", response_model=list[schemas.OrderRead], tags=["orders"])
def list_orders(customer_id: uuid.UUID | None, db: Session = Depends(get_db)):
    stmt = select(models.Order)
    if customer_id:
        stmt = stmt.where(models.Order.customer_id == customer_id)
    
    return db.scalars(stmt).all()

@router.get("/orders/{order_id}", response_model=schemas.OrderRead, tags=["orders"])
def get_order(order_id: uuid.UUID, db: Session = Depends(get_db)):
    order = db.get(models.Order, order_id)
    if not order:
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Order Not Found")
    return order

@router.patch("/orders/{order_id}",response_model=schemas.OrderRead, tags = ["orders"])
def update_order(order_id: uuid.UUID, payload: schemas.OrderUpdate, db: Session = Depends(get_db)):
    order = db.get(models.Order, order_id)
    if not order:
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Order Not Found")
    for k,v in payload.model_dump(exclude_unset=True).items():
        setattr(order,k,v)
    db.commit()
    db.refresh(order)
    return order

@router.patch("/orders/{order_id}/complete", tags = ["orders"])
def complete_order(order_id: uuid.UUID, db: Session = Depends(get_db)):
    order = db.get(models.Order, order_id)
    if not order:
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Order Not Found")
    order.status = enums.OrderStatus.completed
    order.updated_at =datetime.utcnow()
    db.commit()
    return {"message":"Order marked as completed"}

@router.delete("/orders/{order_id}",status_code=204,tags=["orders"])
def delete_order(order_id: uuid.UUID, db: Session = Depends(get_db)):
    order = db.get(models.Order,order_id)
    if not order:
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Order Not Found")
    db.delete(order)
    db.commit()


# Payments

@router.post("/orders/{order_id}/payments", response_model=schemas.PaymentRead, status_code = 201, tags=["payments"])
def create_payment(order_id: uuid.UUID, payload:schemas.PaymentCreate, db: Session = Depends(get_db)):
    if not db.get(models.Order, order_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Order Not Found")
    payment = models.Payment(order_id=order_id, **payload.model_dump(exclude={"order_id"}))
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment

@router.get("/orders/{order_id}/payments", response_model=list[schemas.PaymentRead], tags=["payments"])
def list_payments(order_id: uuid.UUID | None, db: Session = Depends(get_db)):
    if not db.get(models.Order, order_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Order not Found")
    return db.scalars(select(models.Payment).where(models.Payment.order_id == order_id)).all()

@router.patch("/orders/{order_id}/payments/{payment_id}",response_model=schemas.PaymentRead, tags = ["payments"])
def update_payment(order_id: uuid.UUID, payment_id: uuid.UUID, payload: schemas.PaymentUpdate, db: Session = Depends(get_db)):
    payment = db.get(models.Payment, payment_id)
    if not payment or payment.order_id != order_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND,"Payment Not Found")
    for k,v in payload.model_dump(exclude_unset=True).items():
        setattr(payment,k,v)
    db.commit()
    db.refresh(payment)
    return payment

@router.delete("/orders/{order_id}/payments/{payment_id}",status_code=204,tags=["payments"])
def delete_payment(order_id: uuid.UUID, payment_id: uuid.UUID, db: Session = Depends(get_db)):
    payment = db.get(models.Payment,payment_id)
    if not payment or payment.order_id != order_id:
        return HTTPException(status.HTTP_404_NOT_FOUND,"Payment Not Found")
    db.delete(payment)
    db.commit()
    