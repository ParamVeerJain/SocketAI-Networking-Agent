from fastapi import FastAPI
from app.routes import router
from app.db import ensure_indexes

app = FastAPI(title="SocketAI Chat")
app.include_router(router)

@app.on_event("startup")
async def startup(): await ensure_indexes()

@app.get("/health")
async def health(): return {"status": "ok"}