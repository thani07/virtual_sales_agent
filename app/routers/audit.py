import uuid
from fastapi import APIRouter, HTTPException, status, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import models, schemas, enums
from ..database import get_db

router = APIRouter()

# Verification Challenge

@router.post("/verification-challenges", response_model=schemas.VerificationCallRead, status_code=201, tags=["verification_challenges"])
def create_verification_challenge(payload: schemas.VerificationCallCreate, db: Session = Depends(get_db)):
    if not db.get(models.Customer, payload.customer_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    challenge = models.VerificationChallenge(**payload.model_dump())
    db.add(challenge)
    db.commit()
    db.refresh(challenge)
    return challenge


@router.get("/verification-challenges", response_model=list[schemas.VerificationCallRead], tags=["verification_challenges"])
def list_verification_challenges(customer_id: uuid.UUID | None = None, db: Session = Depends(get_db)):
    stmt = select(models.VerificationChallenge)
    if customer_id:
        stmt = stmt.where(models.VerificationChallenge.customer_id == customer_id)
    return db.scalars(stmt).all()


@router.get("/verification-challenges/{challenge_id}", response_model=schemas.VerificationCallRead, tags=["verification_challenges"])
def get_verification_challenge(challenge_id: uuid.UUID, db: Session = Depends(get_db)):
    challenge = db.get(models.VerificationChallenge, challenge_id)
    if not challenge:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Verification Challenge not found")
    return challenge


@router.patch("/verification-challenges/{challenge_id}", response_model=schemas.VerificationCallRead, tags=["verification_challenges"])
def update_challenge(challenge_id: uuid.UUID, payload: schemas.VerificationCallUpdate, db: Session = Depends(get_db)):
    challenge = db.get(models.VerificationChallenge, challenge_id)
    if not challenge:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Verification Challenge not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(challenge, k, v)
    db.commit()
    db.refresh(challenge)
    return challenge


@router.delete("/verification-challenges/{challenge_id}", status_code=204, tags=["verification_challenges"])
def delete_challenge(challenge_id: uuid.UUID, db: Session = Depends(get_db)):
    challenge = db.get(models.VerificationChallenge, challenge_id)
    if not challenge:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Verification Challenge not found")
    db.delete(challenge)
    db.commit()


# AuditLog

@router.post("/audit-logs", response_model=schemas.AuditLogRead, status_code=201, tags=["AuditLogs"])
def create_audit_log(payload: schemas.AuditLogCreate, db: Session = Depends(get_db)):
    log = models.AuditLog(**payload.model_dump())
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


@router.get("/audit-logs", response_model=list[schemas.AuditLogRead], tags=["AuditLogs"])
def list_audit_logs(actor: str | None = None, action: str | None = None, entity: str | None = None, entity_id: uuid.UUID | None = None, skip: int = 0, limit: int = 0, db: Session = Depends(get_db)):
    stmt = select(models.AuditLog)
    if actor:
        stmt = stmt.where(models.AuditLog.actor == actor)
    if action:
        stmt = stmt.where(models.AuditLog.action == action)
    if entity:
        stmt = stmt.where(models.AuditLog.entity == entity)
    if entity_id:
        stmt = stmt.where(models.AuditLog.entity_id == entity_id)
    stmt = stmt.order_by(models.AuditLog.created_at.desc()).offset(skip).limit(limit)
    return db.scalars(stmt).all()


@router.get("/audit-logs/{log_id}", response_model=schemas.AuditLogRead, tags=["AuditLogs"])
def get_audit_log(log_id: uuid.UUID, db: Session = Depends(get_db)):
    log = db.get(models.AuditLog, log_id)
    if not log:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AuditLog not found")
    return log

@router.delete("/audit-logs/{log_id}", status_code=204, tags=["AuditLogs"])
def delete_audit_log(log_id: uuid.UUID, db: Session = Depends(get_db)):
    log = db.get(models.AuditLog, log_id)
    if not log:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AuditLog not found")
    db.delete(log)
    db.commit()