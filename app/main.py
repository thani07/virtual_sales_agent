from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .database import Base, settings, engine
from .routers import customers, conversations, subscriptions, audit, tavus, auth, dashboard

app = FastAPI(
    title="AI Subscription Assistant",
    version="2.0.0",
    description=(
        "API for AI Avatar Subscription Assistant powered by Tavus CVI. "
        "Manage customers, subscriptions, plans, orders, payments, "
        "conversations, tool calls, and Tavus integrations."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(customers.router, prefix="/api/v1")
app.include_router(conversations.router, prefix="/api/v1")
app.include_router(subscriptions.router, prefix="/api/v1")
app.include_router(audit.router, prefix="/api/v1")
app.include_router(tavus.router, prefix="/api/v1")


@app.on_event("startup")
def on_start() -> None:
    if settings.auto_create_tables:
        Base.metadata.create_all(bind=engine)


@app.get("/health", tags=["meta"])
def health() -> dict[str, str]:
    return {"status": "ok"}