from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

class SaveMessage(BaseModel):
    session_id: str
    user_id: str
    role: str
    content: str
    metadata: dict = {}

class CreateSession(BaseModel):
    user_id: str
    title: Optional[str] = None