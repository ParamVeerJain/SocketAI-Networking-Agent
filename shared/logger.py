"""Rich logger with token counting and per-QnA-pair logging."""
import logging
import sys
from typing import Any, Dict, Optional
from rich.logging import RichHandler

_LOGGERS: Dict[str, logging.Logger] = {}


def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    if name in _LOGGERS:
        return _LOGGERS[name]
    logger = logging.getLogger(name)
    logger.setLevel(level)
    handler = RichHandler(rich_tracebacks=True, show_path=False, markup=True)
    handler.setFormatter(logging.Formatter("%(message)s", datefmt="[%X]"))
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.propagate = False
    _LOGGERS[name] = logger
    return logger


def log_qna(
    logger: logging.Logger,
    session_id: str,
    user_msg: str,
    assistant_msg: str,
    usage: Optional[Dict[str, Any]] = None,
    route: Optional[str] = None,
    tool_calls: Optional[list] = None,
) -> None:
    """Log a complete Q&A pair with token usage."""
    usage = usage or {}
    in_tok = usage.get("input_tokens") or usage.get("prompt_tokens", 0)
    out_tok = usage.get("output_tokens") or usage.get("completion_tokens", 0)
    total = in_tok + out_tok
    logger.info(
        f"[bold cyan]QnA[/] sid=[yellow]{session_id[:8]}[/] "
        f"route=[magenta]{route or 'n/a'}[/] "
        f"in_tok=[green]{in_tok}[/] out_tok=[green]{out_tok}[/] "
        f"total=[bold green]{total}[/] "
        f"tools={tool_calls or []}"
    )
    logger.debug(f"USER: {user_msg[:200]}")
    logger.debug(f"ASSISTANT: {assistant_msg[:200]}")