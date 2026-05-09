"""Connectivity diagnostics — ping, traceroute, MTU, dual-stack, TCP probe."""
import re
import socket
from typing import Dict, Any, List
from .command import run, detect_os, cross_ping


def smart_ping(host: str, count: int = 5) -> Dict[str, Any]:
    res = cross_ping(host, count)
    out = res["stdout"]
    loss_match = re.search(r"(\d+(?:\.\d+)?)%\s*(?:packet )?loss", out)
    rtt_match = re.search(r"(?:rtt|round-trip).*?=\s*([\d./]+)", out)
    avg_match = re.search(r"Average\s*=\s*(\d+)", out)
    return {**res,
            "packet_loss_pct": float(loss_match.group(1)) if loss_match else None,
            "rtt_summary": rtt_match.group(1) if rtt_match else (avg_match.group(1) + "ms" if avg_match else None)}


def smart_traceroute(host: str, max_hops: int = 20) -> Dict[str, Any]:
    osn = detect_os()
    cmd = ["tracert", "-h", str(max_hops), "-d", host] if osn == "windows" \
          else ["traceroute", "-m", str(max_hops), "-w", "2", "-n", host]
    rc, out, err = run(cmd, timeout=60)
    hops: List[Dict] = []
    for line in out.splitlines():
        m = re.match(r"\s*(\d+)\s+(.+)", line)
        if m: hops.append({"hop": int(m.group(1)), "raw": m.group(2).strip()})
    return {"target": host, "rc": rc, "hops": hops, "raw": out, "stderr": err}


def mtu_path_discover(host: str, start: int = 1500, floor: int = 1200) -> Dict[str, Any]:
    osn = detect_os()
    df_flag = ["-f"] if osn == "windows" else ["-M", "do"]
    size_flag = "-l" if osn == "windows" else "-s"
    lo, hi = floor, start; best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        payload = mid - 28
        cmd = ["ping", size_flag, str(payload), *df_flag,
               ("-n" if osn == "windows" else "-c"), "1", host]
        rc, out, _ = run(cmd, timeout=8)
        ok = rc == 0 and ("0% loss" in out or "Lost = 0" in out)
        if ok: best = mid; lo = mid + 1
        else: hi = mid - 1
    return {"target": host, "path_mtu": best}


def dual_stack_check(host: str) -> Dict[str, Any]:
    result = {"host": host, "ipv4": None, "ipv6": None,
              "ipv4_reachable": False, "ipv6_reachable": False}
    try: result["ipv4"] = socket.getaddrinfo(host, None, socket.AF_INET)[0][4][0]
    except: pass
    try: result["ipv6"] = socket.getaddrinfo(host, None, socket.AF_INET6)[0][4][0]
    except: pass
    if result["ipv4"]:
        result["ipv4_reachable"] = cross_ping(result["ipv4"], 2)["rc"] == 0
    if result["ipv6"]:
        rc, _, _ = run(["ping", "-6" if detect_os() != "windows" else "-6",
                        "-c" if detect_os() != "windows" else "-n", "2", result["ipv6"]])
        result["ipv6_reachable"] = rc == 0
    return result


def tcp_connect_test(host: str, port: int, timeout: float = 4.0) -> Dict[str, Any]:
    """Plain TCP reachability — useful when ICMP is filtered."""
    import time
    t = time.perf_counter()
    try:
        s = socket.create_connection((host, port), timeout=timeout); s.close()
        return {"host": host, "port": port, "reachable": True,
                "rtt_ms": round((time.perf_counter() - t) * 1000, 2)}
    except Exception as e:
        return {"host": host, "port": port, "reachable": False, "error": str(e)}