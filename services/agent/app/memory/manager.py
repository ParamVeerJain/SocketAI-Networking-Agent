"""Memory orchestrator: talks to memory-service over HTTP, with retries."""
import httpx
from typing import List, Dict
from app.config import settings


def _async_client(timeout: float = 20.0) -> httpx.AsyncClient:
    """httpx client with built-in connection retries — handles transient
    DNS / TCP failures between containers."""
    return httpx.AsyncClient(
        timeout=timeout,
        transport=httpx.AsyncHTTPTransport(retries=3),
    )


class MemoryClient:
    def __init__(self):
        self.base = settings.MEMORY_URL
        self._client = _async_client()

    async def add_episode(self, user_id: str, session_id: str, text: str, role: str):
        try:
            await self._client.post(f"{self.base}/episodic/add",
                json={"user_id": user_id, "session_id": session_id, "text": text, "role": role})
        except Exception: pass  # never block a turn on episodic write failure

    async def recall_episodic(self, user_id: str, query: str, exclude_session: str = None) -> List[Dict]:
        try:
            r = await self._client.post(f"{self.base}/episodic/recall",
                json={"user_id": user_id, "query": query, "top_k": settings.EPISODIC_TOP_K,
                      "exclude_session": exclude_session})
            return r.json().get("results", [])
        except Exception: return []

    async def get_semantic(self, user_id: str) -> str:
        try:
            r = await self._client.get(f"{self.base}/semantic/{user_id}")
            return r.json().get("text", "")
        except Exception: return ""

    async def extract_semantic(self, user_id: str, session_id: str, msg: str):
        try:
            await self._client.post(f"{self.base}/semantic/extract",
                json={"user_id": user_id, "session_id": session_id, "user_message": msg})
        except Exception: pass

    async def record_tool(self, tool: str, success: bool, error: str = None):
        try:
            await self._client.post(f"{self.base}/procedural/record",
                json={"tool": tool, "success": success, "error": error})
        except Exception: pass

    async def get_procedural(self) -> str:
        try:
            r = await self._client.get(f"{self.base}/procedural")
            return r.json().get("text", "")
        except Exception: return ""


class ChatClient:
    def __init__(self):
        self.base = settings.CHAT_URL
        self._client = _async_client()

    async def get_or_create_session(self, session_id, user_id: str) -> str:
        if session_id:
            try:
                r = await self._client.get(f"{self.base}/sessions/{session_id}")
                if r.status_code == 200: return session_id
            except Exception: pass
        r = await self._client.post(f"{self.base}/sessions", json={"user_id": user_id})
        return r.json()["session_id"]

    async def get_recent(self, session_id: str, limit: int) -> List[Dict]:
        try:
            r = await self._client.get(f"{self.base}/messages/{session_id}", params={"limit": limit})
            return r.json()
        except Exception: return []

    async def save(self, session_id: str, user_id: str, role: str, content: str, metadata: dict = None):
        try:
            await self._client.post(f"{self.base}/messages",
                json={"session_id": session_id, "user_id": user_id, "role": role,
                      "content": content, "metadata": metadata or {}})
        except Exception: pass


memory = MemoryClient()
chats = ChatClient()