"""User config in OS-appropriate dir (works Linux/Mac/Windows via platformdirs)."""
import json
import os
from pathlib import Path
from platformdirs import user_config_dir, user_data_dir

APP = "socketai"
CONFIG_DIR = Path(user_config_dir(APP))
DATA_DIR = Path(user_data_dir(APP))
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_FILE = CONFIG_DIR / "config.json"
LAST_SESSION_FILE = DATA_DIR / "last_session"

DEFAULTS = {
    "gateway": os.getenv("SOCKETAI_GATEWAY", "http://localhost:8000"),
    "user": os.getenv("SOCKETAI_USER", "veer"),
    "stack_dir": "",   # path to docker-compose folder; auto-detected if empty
    "auto_start_stack": True,
}

def load() -> dict:
    if CONFIG_FILE.exists():
        try: return {**DEFAULTS, **json.loads(CONFIG_FILE.read_text())}
        except Exception: pass
    return dict(DEFAULTS)

def save(cfg: dict):
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2))

def get_last_session() -> str | None:
    if LAST_SESSION_FILE.exists():
        try: return LAST_SESSION_FILE.read_text().strip() or None
        except Exception: return None
    return None

def set_last_session(sid: str | None):
    if sid: LAST_SESSION_FILE.write_text(sid)
    elif LAST_SESSION_FILE.exists(): LAST_SESSION_FILE.unlink()