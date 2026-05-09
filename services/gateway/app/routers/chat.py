import httpx
from fastapi import APIRouter, HTTPException
from app.config import settings
from shared.schemas import ChatRequest, ChatResponse
from shared.logger import get_logger

logger = get_logger("gateway.chat")
router = APIRouter(tags=["chat"])

@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    # Face-recognition gate (mocked — always True from CLI)
    if not req.face_verified:
        raise HTTPException(401, "Face verification failed")
    if req.user_id != settings.ALLOWED_USER:
        raise HTTPException(403, "Unknown user")

    async with httpx.AsyncClient(timeout=180.0) as client:
        r = await client.post(f"{settings.AGENT_URL}/invoke", json=req.model_dump())
        r.raise_for_status()
        return r.json()