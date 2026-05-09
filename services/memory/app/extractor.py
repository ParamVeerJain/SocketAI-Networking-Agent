"""Decides which utterances graduate to semantic memory.

Strategy: after each user turn, run a cheap LLM extraction asking
"Are there durable user facts here?" with strict structured output.
Only HIGH-confidence, time-stable facts are stored.
"""
import os
import json
from typing import List, Dict
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

EXTRACTOR_MODEL = os.getenv("SUPERVISOR_MODEL", "llama-3.1-8b-instant")
_llm = ChatGroq(model=EXTRACTOR_MODEL, temperature=0)

EXTRACT_SYS = """You extract DURABLE user facts from a single user message.
A durable fact is stable across time (name, OS, home network range, preferred IDE,
job title, owned hardware). NOT durable: today's weather, current task, transient questions.

Return strict JSON: {"facts": [{"category": "...", "key": "...", "value": "...",
"confidence": 0.0-1.0}]}
Categories: identity, preference, environment, skill, owned_resource.
If no durable facts, return {"facts": []}. Do not invent. confidence < 0.7 → skip."""


def extract_facts(user_message: str) -> List[Dict]:
    try:
        resp = _llm.invoke([
            SystemMessage(content=EXTRACT_SYS),
            HumanMessage(content=user_message),
        ])
        text = resp.content.strip()
        # Strip code fences if present
        if text.startswith("```"):
            text = text.split("```")[1].lstrip("json").strip()
        data = json.loads(text)
        return [f for f in data.get("facts", []) if f.get("confidence", 0) >= 0.7]
    except Exception:
        return []