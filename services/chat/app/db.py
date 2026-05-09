import os
from motor.motor_asyncio import AsyncIOMotorClient

client = AsyncIOMotorClient(os.getenv("MONGO_URI"))
db = client[os.getenv("MONGO_DB", "socketai")]
sessions_col = db["sessions"]
messages_col = db["messages"]

async def ensure_indexes():
    await sessions_col.create_index("session_id", unique=True)
    await sessions_col.create_index("user_id")
    await messages_col.create_index([("session_id", 1), ("timestamp", 1)])