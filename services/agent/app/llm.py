"""LLM factories. Two tiers: cheap (router/extractor), expensive (workers)."""
from langchain_groq import ChatGroq
from app.config import settings


def supervisor_llm(temperature: float = 0.0) -> ChatGroq:
    return ChatGroq(model=settings.SUPERVISOR_MODEL, temperature=temperature,
                    api_key=settings.GROQ_API_KEY)


def worker_llm(temperature: float = 0.2) -> ChatGroq:
    return ChatGroq(model=settings.WORKER_MODEL, temperature=temperature,
                    api_key=settings.GROQ_API_KEY)


def count_tokens(text: str) -> int:
    """Cheap estimate: ~1 token per 3.5 chars (good enough for budgeting)."""
    return max(1, int(len(text) / 3.5))