"""HTTP timing breakdown, bandwidth, jitter."""
import asyncio
import socket
import ssl
import statistics
import time
from typing import Dict, Any, List
from urllib.parse import urlparse
import httpx


async def http_timing_breakdown(url: str) -> Dict[str, Any]:
    """Manual breakdown: DNS / TCP connect / TLS handshake / TTFB / total."""
    p = urlparse(url)
    host = p.hostname
    port = p.port or (443 if p.scheme == "https" else 80)
    use_tls = p.scheme == "https"
    path = p.path or "/"
    if p.query: path += "?" + p.query

    out: Dict[str, Any] = {"url": url, "host": host, "port": port}
    t0 = time.perf_counter()
    # DNS
    try:
        ip = socket.gethostbyname(host)
        t_dns = time.perf_counter()
        out["dns_ms"] = round((t_dns - t0) * 1000, 2); out["resolved_ip"] = ip
    except Exception as e:
        return {**out, "error": f"DNS failed: {e}"}

    # TCP
    try:
        sock = socket.create_connection((ip, port), timeout=10)
        t_conn = time.perf_counter()
        out["tcp_ms"] = round((t_conn - t_dns) * 1000, 2)
    except Exception as e:
        return {**out, "error": f"TCP failed: {e}"}

    # TLS
    if use_tls:
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
            sock = ctx.wrap_socket(sock, server_hostname=host)
            t_tls = time.perf_counter()
            out["tls_ms"] = round((t_tls - t_conn) * 1000, 2)
            out["tls_version"] = sock.version()
        except Exception as e:
            sock.close(); return {**out, "error": f"TLS failed: {e}"}
    else:
        t_tls = t_conn

    # Send request
    try:
        req = (f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUser-Agent: SocketAI\r\n"
               f"Connection: close\r\nAccept: */*\r\n\r\n")
        sock.sendall(req.encode())
        # Wait for first byte
        buf = b""; first_byte_at = None
        while True:
            chunk = sock.recv(4096)
            if not chunk: break
            if first_byte_at is None: first_byte_at = time.perf_counter()
            buf += chunk
            if len(buf) > 65536: break
        t_end = time.perf_counter()
        out["ttfb_ms"] = round((first_byte_at - t_tls) * 1000, 2) if first_byte_at else None
        out["total_ms"] = round((t_end - t0) * 1000, 2)
        # Parse status line
        first_line = buf.split(b"\r\n", 1)[0].decode(errors="replace")
        out["status_line"] = first_line
        out["bytes_received"] = len(buf)
    except Exception as e:
        out["request_error"] = str(e)
    finally:
        try: sock.close()
        except: pass
    return out


async def bandwidth_estimate(url: str, max_bytes: int = 10_000_000, max_seconds: int = 10) -> Dict[str, Any]:
    """Download a URL and measure throughput. Use for any large file the user has rights to."""
    received = 0
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=max_seconds + 5, verify=False) as c:
            async with c.stream("GET", url) as r:
                async for chunk in r.aiter_bytes():
                    received += len(chunk)
                    if received >= max_bytes or time.perf_counter() - t0 > max_seconds: break
    except Exception as e:
        return {"url": url, "error": str(e)}
    elapsed = time.perf_counter() - t0
    mbps = (received * 8) / 1_000_000 / max(0.001, elapsed)
    return {"url": url, "bytes": received, "seconds": round(elapsed, 2),
            "throughput_mbps": round(mbps, 2)}


async def jitter_measure(host: str, count: int = 30, interval: float = 0.2) -> Dict[str, Any]:
    """TCP-connect probe to measure jitter (RTT variance)."""
    rtts: List[float] = []
    fails = 0
    for _ in range(count):
        t = time.perf_counter()
        try:
            s = socket.create_connection((host, 443), timeout=2)
            rtts.append((time.perf_counter() - t) * 1000)
            s.close()
        except Exception:
            fails += 1
        await asyncio.sleep(interval)
    if not rtts: return {"host": host, "all_failed": True}
    return {"host": host, "samples": len(rtts), "fails": fails,
            "min_ms": round(min(rtts), 2), "max_ms": round(max(rtts), 2),
            "avg_ms": round(statistics.mean(rtts), 2),
            "median_ms": round(statistics.median(rtts), 2),
            "stdev_ms": round(statistics.stdev(rtts), 2) if len(rtts) > 1 else 0,
            "jitter_score": round(statistics.stdev(rtts) / statistics.mean(rtts), 3) if len(rtts) > 1 else 0}