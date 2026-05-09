"""Pydantic models shared across services."""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system", "tool"]
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    session_id: Optional[str] = None  # None = new session
    user_id: str = "veer"
    message: str
    face_verified: bool = True        # mocked black box always passes


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    route: str
    tool_calls: List[str] = []
    usage: Dict[str, int] = Field(default_factory=dict)


class Session(BaseModel):
    session_id: str
    user_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0