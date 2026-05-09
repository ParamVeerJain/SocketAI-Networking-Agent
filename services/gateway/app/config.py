import os
class Settings:
    AGENT_URL = os.getenv("AGENT_URL", "http://agent:8001")
    CHAT_URL = os.getenv("CHAT_URL", "http://chat:8002")
    ALLOWED_USER = os.getenv("ALLOWED_USER", "veer")
settings = Settings()