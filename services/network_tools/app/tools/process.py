"""Local system networking — extends v1."""
import psutil
import re
from typing import Dict, Any, List
from .command import run, detect_os

def list_processes_with_endpoints() -> List[Dict[str, Any]]:
    """Returns processes with their listening sockets and active connections."""
    by_pid: Dict[int, Dict[str, Any]] = {}
    try:
        conns = psutil.net_connections(kind="inet")
    except (psutil.AccessDenied, RuntimeError, OSError) as e:
        return [{"error": f"net_connections unavailable: {e}"}]
    for c in conns:
        if c.pid is None: continue
        entry = by_pid.setdefault(c.pid, {"pid": c.pid, "listening": [], "established": []})
        laddr = f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else None
        raddr = f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else None
        if c.status == psutil.CONN_LISTEN and laddr:
            entry["listening"].append({"addr": laddr, "type": "tcp" if c.type == 1 else "udp"})
        elif c.status == psutil.CONN_ESTABLISHED and laddr and raddr:
            entry["established"].append({"local": laddr, "remote": raddr})

    out = []
    for pid, ep in by_pid.items():
        try:
            p = psutil.Process(pid)
            ep.update({
                "name": p.name(), "exe": p.exe() if p.exe() else "",
                "cmdline": " ".join(p.cmdline()[:6]),
                "username": p.username(),
                "cpu_percent": p.cpu_percent(interval=0.05),
                "memory_mb": round(p.memory_info().rss / 1024 / 1024, 1),
            })
            out.append(ep)
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            ep.update({"name": "?", "note": "process info unavailable"})
            out.append(ep)
    return sorted(out, key=lambda x: -len(x.get("listening", [])))

def routing_table() -> Dict[str, Any]:
    osn = detect_os()
    if osn == "windows":
        rc, out, err = run(["route", "print"])
    elif osn == "darwin":
        rc, out, err = run(["netstat", "-rn"])
    else:
        rc, out, err = run(["ip", "route"])
    routes = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith(("Kernel", "Destination", "Iface", "Network")): continue
        routes.append(line)
    return {"os": osn, "rc": rc, "routes": routes[:200], "raw": out[:4000]}


def arp_table() -> Dict[str, Any]:
    osn = detect_os()
    cmd = ["arp", "-a"] if osn != "linux" else ["ip", "neigh"]
    rc, out, err = run(cmd)
    entries = [l for l in out.splitlines() if l.strip()]
    return {"os": osn, "rc": rc, "entries": entries[:200]}


def listening_sockets() -> Dict[str, Any]:
    """Detailed listening sockets per process."""
    out = []
    for c in psutil.net_connections(kind="inet"):
        if c.status != psutil.CONN_LISTEN: continue
        try:
            p = psutil.Process(c.pid) if c.pid else None
            out.append({
                "addr": f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else None,
                "type": "tcp" if c.type == 1 else "udp",
                "pid": c.pid, "process": p.name() if p else None,
                "user": p.username() if p else None,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return {"listening": out}


def firewall_rules() -> Dict[str, Any]:
    osn = detect_os()
    if osn == "linux":
        rc, out, err = run(["iptables", "-L", "-n"], timeout=10)
        if rc != 0: rc, out, err = run(["nft", "list", "ruleset"], timeout=10)
    elif osn == "darwin":
        rc, out, err = run(["pfctl", "-sr"], timeout=10)
    else:
        rc, out, err = run(["netsh", "advfirewall", "show", "allprofiles"], timeout=10)
    return {"os": osn, "rc": rc, "rules": out[:5000], "stderr": err[:500]}


def interface_stats() -> Dict[str, Any]:
    out = {}
    for nic, addrs in psutil.net_if_addrs().items():
        ipv4 = next((a.address for a in addrs if a.family.name == "AF_INET"), None)
        ipv6 = next((a.address for a in addrs if a.family.name == "AF_INET6"), None)
        mac = next((a.address for a in addrs if a.family.name == "AF_LINK" or a.family.name == "AF_PACKET"), None)
        stats = psutil.net_if_stats().get(nic)
        io = psutil.net_io_counters(pernic=True).get(nic)
        out[nic] = {
            "ipv4": ipv4, "ipv6": ipv6, "mac": mac,
            "is_up": stats.isup if stats else False,
            "speed_mbps": stats.speed if stats else 0,
            "mtu": stats.mtu if stats else 0,
            "bytes_sent": io.bytes_sent if io else 0,
            "bytes_recv": io.bytes_recv if io else 0,
            "drop_in": io.dropin if io else 0,
            "errors_in": io.errin if io else 0,
        }
    return {"interfaces": out}


def wifi_scan() -> Dict[str, Any]:
    """Cross-OS Wi-Fi scan. Inside container shows container's view; for host use host_agent."""
    osn = detect_os()
    if osn == "linux":
        rc, out, err = run(["iw", "dev"], timeout=8)
        if rc != 0: return {"os": osn, "error": "iw not available", "stderr": err}
        rc, out, _ = run(["iwlist", "scan"], timeout=15)
        return {"os": osn, "rc": rc, "raw": out[:6000]}
    if osn == "darwin":
        airport = "/System/Library/PrivateFrameworks/Apple80211.framework/Versions/A/Resources/airport"
        rc, out, err = run([airport, "-s"], timeout=15)
        return {"os": osn, "rc": rc, "raw": out[:6000], "stderr": err}
    if osn == "windows":
        rc, out, err = run(["netsh", "wlan", "show", "networks", "mode=bssid"], timeout=15)
        return {"os": osn, "rc": rc, "raw": out[:6000], "stderr": err}
    return {"os": osn, "error": "unsupported"}