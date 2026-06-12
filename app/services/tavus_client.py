"""
Tavus API client — thin wrapper over the Tavus REST API.
Handles conversation creation and context management.
"""

import httpx
from ..database import settings

HEADERS = {
    "Content-Type": "application/json",
    "x-api-key": settings.tavus_api_key,
}
BASE = settings.tavus_base_url


async def create_conversation(
    customer_id: str,
    conversational_context: str,
    callback_url: str | None = None,
    memory_store_key: str | None = None,
) -> dict:
    """Create a Tavus conversation with customer context injected."""
    body: dict = {
        "persona_id": settings.tavus_persona_id,
        "conversational_context": conversational_context,
    }
    if callback_url:
        body["callback_url"] = callback_url
    if memory_store_key:
        body["memory_stores"] = [memory_store_key]

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(f"{BASE}/v2/conversations", headers=HEADERS, json=body)
        resp.raise_for_status()
        return resp.json()


async def get_conversation(tavus_conversation_id: str) -> dict:
    """Fetch conversation details from Tavus."""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(f"{BASE}/v2/conversations/{tavus_conversation_id}", headers=HEADERS)
        resp.raise_for_status()
        return resp.json()


async def end_conversation(tavus_conversation_id: str) -> dict:
    """End an active Tavus conversation."""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(f"{BASE}/v2/conversations/{tavus_conversation_id}/end", headers=HEADERS)
        resp.raise_for_status()
        return resp.json()