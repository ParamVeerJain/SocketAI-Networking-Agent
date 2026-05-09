from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Optional, Dict
from app import episodic, semantic, procedural, extractor

app = FastAPI(title="SocketAI Memory")

class AddEpisode(BaseModel):
    user_id: str; session_id: str; text: str; role: str

class RecallReq(BaseModel):
    user_id: str; query: str; top_k: int = 4; exclude_session: Optional[str] = None

class ToolUse(BaseModel):
    tool: str; success: bool; error: Optional[str] = None; args_signature: str = ""

class ExtractReq(BaseModel):
    user_id: str; session_id: str; user_message: str

@app.post("/episodic/add")
async def add_ep(r: AddEpisode):
    eid = episodic.add_episode(r.user_id, r.session_id, r.text, r.role)
    return {"id": eid}

@app.post("/episodic/recall")
async def recall_ep(r: RecallReq):
    return {"results": episodic.recall(r.user_id, r.query, r.top_k, r.exclude_session)}

@app.get("/semantic/{user_id}")
async def get_sem(user_id: str):
    return {"facts": semantic.get_facts(user_id), "text": semantic.facts_as_text(user_id)}

@app.post("/semantic/extract")
async def extract(r: ExtractReq):
    """Extract facts from a user message and persist them."""
    facts = extractor.extract_facts(r.user_message)
    for f in facts:
        semantic.upsert_fact(
            user_id=r.user_id, category=f["category"],
            key=f["key"], value=f["value"],
            source_session=r.session_id, confidence=f["confidence"],
        )
    return {"extracted": len(facts), "facts": facts}

@app.post("/procedural/record")
async def rec_tool(r: ToolUse):
    procedural.record_tool_use(r.tool, r.success, r.error, r.args_signature)
    return {"ok": True}

@app.get("/procedural")
async def get_proc():
    return {"habits": procedural.get_all(), "text": procedural.habits_as_text()}

@app.get("/health")
async def h(): return {"status": "ok"}