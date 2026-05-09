from fastapi import FastAPI
from app.routes import router

app = FastAPI(title="SocketAI Network Tools")
app.include_router(router)

@app.get("/health")
async def h(): return {"status": "ok"}