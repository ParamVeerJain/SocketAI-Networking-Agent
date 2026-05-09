"""Cross-platform whitelisted command execution."""
import platform
import shutil
import subprocess
from typing import List, Tuple

ALLOWED_BINARIES = {
    "ping", "traceroute", "tracert", "mtr", "mtr-tiny",
    "nslookup", "dig", "host",
    "ip", "ifconfig", "ipconfig", "netstat", "ss", "arp", "iw", "iwlist",
    "nmap", "curl", "wget", "route", "openssl",
    "iptables", "nft", "netsh", "pfctl",
    "airport",
}


def _which(name: str) -> str | None: return shutil.which(name)


def detect_os() -> str:
    s = platform.system().lower()
    return "darwin" if s == "darwin" else ("windows" if "win" in s else "linux")


def run(argv: List[str], timeout: int = 30) -> Tuple[int, str, str]:
    if not argv: return 1, "", "empty argv"
    if argv[0] not in ALLOWED_BINARIES:
        return 1, "", f"binary not allowed: {argv[0]}"
    if not _which(argv[0]):
        return 1, "", f"binary not installed: {argv[0]}"
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, shell=False)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"timeout after {timeout}s"
    except Exception as e:
        return 1, "", str(e)


def cross_ping(host: str, count: int = 4) -> dict:
    osn = detect_os()
    flag = "-n" if osn == "windows" else "-c"
    rc, out, err = run(["ping", flag, str(count), host])
    return {"os": osn, "rc": rc, "stdout": out, "stderr": err}