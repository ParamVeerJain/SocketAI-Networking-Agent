"""Manage the docker compose stack from the CLI."""
import os
import subprocess
import shutil
from pathlib import Path
from typing import Optional

def find_compose_file(start: Optional[str] = None) -> Optional[Path]:
    """Walk up from CWD (or supplied dir) looking for docker-compose.yml."""
    cur = Path(start or os.getcwd()).resolve()
    for p in [cur, *cur.parents]:
        f = p / "docker-compose.yml"
        if f.exists(): return f
    return None

def docker_available() -> bool:
    return shutil.which("docker") is not None

def compose_cmd() -> list[str]:
    # Modern: `docker compose`. Legacy: `docker-compose`.
    if shutil.which("docker"): return ["docker", "compose"]
    if shutil.which("docker-compose"): return ["docker-compose"]
    return []

def stack_up(compose_path: Path) -> int:
    return subprocess.run([*compose_cmd(), "-f", str(compose_path), "up", "-d", "--build"],
                          cwd=compose_path.parent).returncode

def stack_down(compose_path: Path) -> int:
    return subprocess.run([*compose_cmd(), "-f", str(compose_path), "down"],
                          cwd=compose_path.parent).returncode

def stack_logs(compose_path: Path, follow: bool = True, service: Optional[str] = None) -> int:
    args = [*compose_cmd(), "-f", str(compose_path), "logs"]
    if follow: args.append("-f")
    if service: args.append(service)
    return subprocess.run(args, cwd=compose_path.parent).returncode

def stack_status(compose_path: Path) -> int:
    return subprocess.run([*compose_cmd(), "-f", str(compose_path), "ps"],
                          cwd=compose_path.parent).returncode