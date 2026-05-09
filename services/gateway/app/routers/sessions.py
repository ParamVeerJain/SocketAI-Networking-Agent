import httpx
from fastapi import APIRouter
from app.config import settings

router = APIRouter(tags=["sessions"])

@router.get("/sessions")
async def list_sessions(user_id: str = "veer"):
    async with httpx.AsyncClient() as c:
        r = await c.get(f"{settings.CHAT_URL}/sessions", params={"user_id": user_id})
        return r.json()

@router.get("/sessions/{session_id}")
async def get_session(session_id: str):
    async with httpx.AsyncClient() as c:
        r = await c.get(f"{settings.CHAT_URL}/sessions/{session_id}")
        return r.json()

@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    async with httpx.AsyncClient() as c:
        r = await c.delete(f"{settings.CHAT_URL}/sessions/{session_id}")
        return r.json()