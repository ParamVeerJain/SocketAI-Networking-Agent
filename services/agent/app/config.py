import os
class Settings:
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    SUPERVISOR_MODEL = os.getenv("SUPERVISOR_MODEL", "llama-3.1-8b-instant")
    WORKER_MODEL = os.getenv("WORKER_MODEL", "llama-3.3-70b-versatile")
    MEMORY_URL = os.getenv("MEMORY_URL", "http://memory:8003")
    CHAT_URL = os.getenv("CHAT_URL", "http://chat:8002")
    NETWORK_TOOLS_URL = os.getenv("NETWORK_TOOLS_URL", "http://network_tools:8004")
    WORKING_WINDOW = int(os.getenv("WORKING_WINDOW", "8"))
    EPISODIC_TOP_K = int(os.getenv("EPISODIC_TOP_K", "4"))
    MAX_CONTEXT_TOKENS = int(os.getenv("MAX_CONTEXT_TOKENS", "6000"))
    ALLOWED_USER = os.getenv("ALLOWED_USER", "veer")
settings = Settings()