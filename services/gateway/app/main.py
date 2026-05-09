from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import chat, sessions
from shared.logger import get_logger

logger = get_logger("gateway")
app = FastAPI(title="SocketAI Gateway", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(chat.router, prefix="/api")
app.include_router(sessions.router, prefix="/api")

@app.get("/health")
async def health(): return {"status": "ok"}