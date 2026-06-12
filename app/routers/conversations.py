import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import models, enums, schemas
from ..database import get_db

router = APIRouter()


# ── Conversations ──

@router.post("/conversations", response_model=schemas.ConversationRead, status_code=201, tags=["conversations"])
def create_conversation(payload: schemas.ConversationCreate, db: Session = Depends(get_db)):
    if not db.get(models.Customer, payload.customer_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer Not Found")
    conv = models.Conversation(**payload.model_dump())
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv

@router.get("/conversations", response_model=list[schemas.ConversationRead], tags=["conversations"])
def list_conversations(customer_id: uuid.UUID | None = None, conv_status: str | None = None, db: Session = Depends(get_db)):
    stmt = select(models.Conversation)
    if customer_id:
        stmt = stmt.where(models.Conversation.customer_id == customer_id)
    if conv_status:
        stmt = stmt.where(models.Conversation.status == conv_status)
    return db.scalars(stmt).all()

@router.get("/conversations/{conv_id}", response_model=schemas.ConversationRead, tags=["conversations"])
def get_conversation(conv_id: uuid.UUID, db: Session = Depends(get_db)):
    conv = db.get(models.Conversation, conv_id)
    if not conv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not Found")
    return conv

@router.patch("/conversations/{conv_id}", response_model=schemas.ConversationRead, tags=["conversations"])
def update_conversation(conv_id: uuid.UUID, payload: schemas.ConversationUpdate, db: Session = Depends(get_db)):
    conv = db.get(models.Conversation, conv_id)
    if not conv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation Not Found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(conv, k, v)
    db.commit()
    db.refresh(conv)
    return conv

@router.delete("/conversations/{conv_id}", status_code=204, tags=["conversations"])
def delete_conversation(conv_id: uuid.UUID, db: Session = Depends(get_db)):
    conv = db.get(models.Conversation, conv_id)
    if not conv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation Not Found")
    db.delete(conv)
    db.commit()


# ── Transcripts ──

@router.post("/conversations/{conv_id}/transcripts", response_model=schemas.TranscriptRead, status_code=201, tags=["transcripts"])
def create_transcript(conv_id: uuid.UUID, payload: schemas.TranscriptCreate, db: Session = Depends(get_db)):
    if not db.get(models.Conversation, conv_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation Not Found")
    transcript = models.Transcript(conversation_id=conv_id, **payload.model_dump(exclude={"conversation_id"}))
    db.add(transcript)
    db.commit()
    db.refresh(transcript)
    return transcript

@router.get("/conversations/{conv_id}/transcripts", response_model=list[schemas.TranscriptRead], tags=["transcripts"])
def list_transcripts(conv_id: uuid.UUID, db: Session = Depends(get_db)):
    if not db.get(models.Conversation, conv_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return db.scalars(select(models.Transcript).where(models.Transcript.conversation_id == conv_id)).all()

@router.get("/conversations/{conv_id}/transcripts/{transcript_id}", response_model=schemas.TranscriptRead, tags=["transcripts"])
def get_transcript(conv_id: uuid.UUID, transcript_id: uuid.UUID, db: Session = Depends(get_db)):
    transcript = db.get(models.Transcript, transcript_id)
    if not transcript or transcript.conversation_id != conv_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transcript not Found")
    return transcript

@router.patch("/conversations/{conv_id}/transcripts/{transcript_id}", response_model=schemas.TranscriptRead, tags=["transcripts"])
def update_transcript(conv_id: uuid.UUID, transcript_id: uuid.UUID, payload: schemas.TranscriptUpdate, db: Session = Depends(get_db)):
    transcript = db.get(models.Transcript, transcript_id)
    if not transcript or transcript.conversation_id != conv_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transcript Not Found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(transcript, k, v)
    db.commit()
    db.refresh(transcript)
    return transcript

@router.delete("/conversations/{conv_id}/transcripts/{transcript_id}", status_code=204, tags=["transcripts"])
def delete_transcript(conv_id: uuid.UUID, transcript_id: uuid.UUID, db: Session = Depends(get_db)):
    transcript = db.get(models.Transcript, transcript_id)
    if not transcript or transcript.conversation_id != conv_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transcript Not Found")
    db.delete(transcript)
    db.commit()


# ── Tool Calls ──

@router.post("/conversations/{conv_id}/tool-calls", response_model=schemas.ToolCallRead, status_code=201, tags=["tool_calls"])  # FIXED: was ToolCallCreate
def create_tool_call(conv_id: uuid.UUID, payload: schemas.ToolCallCreate, db: Session = Depends(get_db)):
    if not db.get(models.Conversation, conv_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation Not Found")
    tool_call = models.ToolCall(conversation_id=conv_id, **payload.model_dump(exclude={"conversation_id"}))
    db.add(tool_call)
    db.commit()
    db.refresh(tool_call)
    return tool_call

@router.get("/conversations/{conv_id}/tool-calls", response_model=list[schemas.ToolCallRead], tags=["tool_calls"])
def list_tool_calls(conv_id: uuid.UUID, db: Session = Depends(get_db)):
    if not db.get(models.Conversation, conv_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return db.scalars(select(models.ToolCall).where(models.ToolCall.conversation_id == conv_id)).all()

@router.patch("/conversations/{conv_id}/tool-calls/{call_id}", response_model=schemas.ToolCallRead, tags=["tool_calls"])
def update_tool_call(conv_id: uuid.UUID, call_id: uuid.UUID, payload: schemas.ToolCallUpdate, db: Session = Depends(get_db)):
    tool_call = db.get(models.ToolCall, call_id)
    if not tool_call or tool_call.conversation_id != conv_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "ToolCall Not Found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(tool_call, k, v)
    db.commit()
    db.refresh(tool_call)
    return tool_call

@router.delete("/conversations/{conv_id}/tool-calls/{call_id}", status_code=204, tags=["tool_calls"])
def delete_tool_call(conv_id: uuid.UUID, call_id: uuid.UUID, db: Session = Depends(get_db)):
    tool_call = db.get(models.ToolCall, call_id)
    if not tool_call or tool_call.conversation_id != conv_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "ToolCall Not Found")
    db.delete(tool_call)
    db.commit()


# ── Objective Completions (NEW) ──

@router.post("/conversations/{conv_id}/objective-completions", response_model=schemas.ObjectiveCompletionRead, status_code=201, tags=["objective_completions"])
def create_objective_completion(conv_id: uuid.UUID, payload: schemas.ObjectiveCompletionCreate, db: Session = Depends(get_db)):
    if not db.get(models.Conversation, conv_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation Not Found")
    obj = models.ObjectiveCompletion(conversation_id=conv_id, **payload.model_dump(exclude={"conversation_id"}))
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

@router.get("/conversations/{conv_id}/objective-completions", response_model=list[schemas.ObjectiveCompletionRead], tags=["objective_completions"])
def list_objective_completions(conv_id: uuid.UUID, db: Session = Depends(get_db)):
    if not db.get(models.Conversation, conv_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return db.scalars(
        select(models.ObjectiveCompletion)
        .where(models.ObjectiveCompletion.conversation_id == conv_id)
        .order_by(models.ObjectiveCompletion.completed_at)
    ).all()


# ── Guardrail Triggers (NEW) ──

@router.post("/conversations/{conv_id}/guardrail-triggers", response_model=schemas.GuardrailTriggerRead, status_code=201, tags=["guardrail_triggers"])
def create_guardrail_trigger(conv_id: uuid.UUID, payload: schemas.GuardrailTriggerCreate, db: Session = Depends(get_db)):
    if not db.get(models.Conversation, conv_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation Not Found")
    trigger = models.GuardrailTrigger(conversation_id=conv_id, **payload.model_dump(exclude={"conversation_id"}))
    db.add(trigger)
    db.commit()
    db.refresh(trigger)
    return trigger

@router.get("/conversations/{conv_id}/guardrail-triggers", response_model=list[schemas.GuardrailTriggerRead], tags=["guardrail_triggers"])
def list_guardrail_triggers(conv_id: uuid.UUID, db: Session = Depends(get_db)):
    if not db.get(models.Conversation, conv_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return db.scalars(
        select(models.GuardrailTrigger)
        .where(models.GuardrailTrigger.conversation_id == conv_id)
        .order_by(models.GuardrailTrigger.triggered_at)
    ).all()