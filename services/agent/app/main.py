from fastapi import FastAPI, HTTPException
from app.graph.builder import GRAPH
from app.memory.manager import chats
from app.auth.face_recognition import verify
from app.config import settings
from shared.schemas import ChatRequest, ChatResponse
from shared.logger import get_logger, log_qna

logger = get_logger("agent")
app = FastAPI(title="SocketAI Agent")


@app.post("/invoke", response_model=ChatResponse)
async def invoke(req: ChatRequest):
    ok, user = verify()
    if not ok or user != settings.ALLOWED_USER:
        raise HTTPException(401, "face verification failed")

    sid = await chats.get_or_create_session(req.session_id, req.user_id)

    initial = {
        "user_id": req.user_id, "session_id": sid,
        "face_verified": req.face_verified, "user_input": req.message,
        "messages": [], "tool_calls": [], "usage": {},
    }
    result = await GRAPH.ainvoke(initial)
    log_qna(logger, sid, req.message, result.get("final_answer", ""),
            usage=result.get("usage", {}), route=result.get("next_agent"),
            tool_calls=result.get("tool_calls", []))
    return ChatResponse(
        session_id=sid,
        reply=result.get("final_answer", ""),
        route=result.get("next_agent", "general_chat"),
        tool_calls=result.get("tool_calls", []),
        usage=result.get("usage", {}),
    )


@app.get("/health")
async def health(): return {"status": "ok"}