"""Working-memory window + summarization to stay under token budget."""
from typing import List, Dict
from langchain_core.messages import SystemMessage, HumanMessage
from app.llm import supervisor_llm, count_tokens
from app.config import settings


SUMMARIZE_SYS = """Summarize the following conversation excerpt in <=120 words.
Keep concrete facts, decisions, errors, and tools used. Drop chit-chat. Third person."""


def trim_window(history: List[Dict], window: int = None) -> List[Dict]:
    """Keep only last N messages."""
    n = window or settings.WORKING_WINDOW
    return history[-n:] if len(history) > n else history


async def maybe_summarize(history: List[Dict], budget: int = None) -> tuple[str, List[Dict]]:
    """If history exceeds token budget, summarize the oldest portion.
    Returns (summary_text, kept_recent_messages).
    """
    budget = budget or settings.MAX_CONTEXT_TOKENS
    total = sum(count_tokens(m["content"]) for m in history)
    if total <= budget or len(history) <= settings.WORKING_WINDOW:
        return "", history
    keep = settings.WORKING_WINDOW
    older, recent = history[:-keep], history[-keep:]
    older_text = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in older)
    llm = supervisor_llm()
    resp = await llm.ainvoke([
        SystemMessage(content=SUMMARIZE_SYS),
        HumanMessage(content=older_text[:8000]),  # truncate input safety
    ])
    return resp.content.strip(), recent