"""Async-ish HTTP client for the gateway."""
import httpx
from typing import Optional, List, Dict


class Gateway:
    def __init__(self, base: str): self.base = base.rstrip("/")

    def health(self) -> bool:
        try:
            r = httpx.get(f"{self.base}/health", timeout=2)
            return r.status_code == 200
        except Exception: return False

    def chat(self, session_id: Optional[str], user_id: str, message: str,
             face_verified: bool = True, timeout: float = 300) -> Dict:
        payload = {"session_id": session_id, "user_id": user_id,
                   "message": message, "face_verified": face_verified}
        r = httpx.post(f"{self.base}/api/chat", json=payload, timeout=timeout)
        r.raise_for_status(); return r.json()

    def list_sessions(self, user_id: str) -> List[Dict]:
        r = httpx.get(f"{self.base}/api/sessions", params={"user_id": user_id}, timeout=15)
        r.raise_for_status(); return r.json()

    def get_session(self, session_id: str) -> Dict:
        r = httpx.get(f"{self.base}/api/sessions/{session_id}", timeout=15)
        r.raise_for_status(); return r.json()

    def delete_session(self, session_id: str) -> Dict:
        r = httpx.delete(f"{self.base}/api/sessions/{session_id}", timeout=15)
        r.raise_for_status(); return r.json()