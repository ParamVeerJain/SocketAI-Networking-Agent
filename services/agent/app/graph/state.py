"""Graph state — shared across all nodes."""
from typing import TypedDict, List, Dict, Any, Annotated
from operator import add
from langchain_core.messages import BaseMessage


class SocketAIState(TypedDict, total=False):
    # Identity / session
    user_id: str
    session_id: str
    face_verified: bool
    # Inputs
    user_input: str
    # Memory context
    semantic_context: str   # facts string
    episodic_context: str   # retrieved past chats
    procedural_context: str # tool habits
    summary: str            # rolling summary of older messages
    # Conversation
    messages: Annotated[List[BaseMessage], add]
    # Routing
    next_agent: str         # supervisor decision
    route_reason: str
    # Output
    final_answer: str
    tool_calls: List[str]
    usage: Dict[str, int]