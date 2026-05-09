"""Procedural memory: tool usage habits (success/failure stats)."""
import json
import os
from datetime import datetime
from threading import Lock

PATH = os.getenv("PROCEDURAL_PATH", "/data/procedural/habits.json")
os.makedirs(os.path.dirname(PATH), exist_ok=True)
_lock = Lock()


def _load() -> dict:
    if not os.path.exists(PATH): return {}
    try:
        with open(PATH) as f: return json.load(f)
    except Exception: return {}


def _save(d: dict):
    with open(PATH, "w") as f: json.dump(d, f, indent=2)


def record_tool_use(tool: str, success: bool, error: str | None = None,
                    args_signature: str = ""):
    """Track every tool invocation."""
    with _lock:
        d = _load()
        entry = d.setdefault(tool, {"calls": 0, "successes": 0, "failures": 0,
                                     "recent_errors": [], "common_args": {}})
        entry["calls"] += 1
        if success: entry["successes"] += 1
        else:
            entry["failures"] += 1
            if error:
                entry["recent_errors"].append({"err": error, "at": datetime.utcnow().isoformat()})
                entry["recent_errors"] = entry["recent_errors"][-5:]
        if args_signature:
            entry["common_args"][args_signature] = entry["common_args"].get(args_signature, 0) + 1
        _save(d)


def habits_as_text() -> str:
    """Render habits as a context snippet for the supervisor."""
    d = _load()
    if not d: return ""
    lines = []
    for tool, s in d.items():
        rate = s["successes"] / max(1, s["calls"])
        lines.append(f"- {tool}: {s['calls']} calls, success {rate:.0%}")
    return "Tool history:\n" + "\n".join(lines)


def get_all() -> dict: return _load()