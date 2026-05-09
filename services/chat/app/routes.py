import uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException
from app.db import sessions_col, messages_col
from app.models import SaveMessage, CreateSession

router = APIRouter()

@router.post("/sessions")
async def create_session(req: CreateSession):
    sid = str(uuid.uuid4())
    now = datetime.utcnow()
    doc = {
        "session_id": sid, "user_id": req.user_id,
        "title": req.title or "New conversation",
        "created_at": now, "updated_at": now, "message_count": 0,
    }
    await sessions_col.insert_one(doc)
    doc.pop("_id", None)
    return doc

@router.get("/sessions")
async def list_sessions(user_id: str):
    cursor = sessions_col.find({"user_id": user_id}, {"_id": 0}).sort("updated_at", -1)
    return await cursor.to_list(length=200)

@router.get("/sessions/{session_id}")
async def get_session(session_id: str):
    sess = await sessions_col.find_one({"session_id": session_id}, {"_id": 0})
    if not sess: raise HTTPException(404, "Session not found")
    msgs = await messages_col.find(
        {"session_id": session_id}, {"_id": 0}
    ).sort("timestamp", 1).to_list(length=10000)
    return {"session": sess, "messages": msgs}

@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    await messages_col.delete_many({"session_id": session_id})
    await sessions_col.delete_one({"session_id": session_id})
    return {"deleted": True}

@router.post("/messages")
async def save_message(m: SaveMessage):
    doc = m.model_dump()
    doc["timestamp"] = datetime.utcnow()
    await messages_col.insert_one(doc)
    await sessions_col.update_one(
        {"session_id": m.session_id},
        {"$inc": {"message_count": 1}, "$set": {"updated_at": doc["timestamp"]}},
    )
    # Auto-title from first user message
    if m.role == "user":
        sess = await sessions_col.find_one({"session_id": m.session_id})
        if sess and sess.get("message_count", 0) <= 1:
            await sessions_col.update_one(
                {"session_id": m.session_id},
                {"$set": {"title": m.content[:60]}},
            )
    return {"saved": True}

@router.get("/messages/{session_id}")
async def get_messages(session_id: str, limit: int = 50):
    cursor = messages_col.find(
        {"session_id": session_id}, {"_id": 0}
    ).sort("timestamp", -1).limit(limit)
    msgs = await cursor.to_list(length=limit)
    return list(reversed(msgs))