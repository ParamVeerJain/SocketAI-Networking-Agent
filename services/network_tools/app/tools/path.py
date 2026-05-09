"""Path analysis: ASN lookup, GeoIP, MTR-style rolling probes, anycast detection."""
import asyncio
import re
import socket
import statistics
import time
from typing import Dict, Any, List
import dns.resolver
import httpx

from .command import run, detect_os


# ---------------- ASN via Team Cymru DNS ----------------
def asn_lookup(ip: str) -> Dict[str, Any]:
    """Map IP → ASN/Org via Team Cymru's DNS interface (no API key)."""
    try:
        # Reverse the IP for the DNS query
        if ":" in ip:
            return {"error": "IPv6 ASN lookup not implemented"}
        rev = ".".join(reversed(ip.split(".")))
        q = f"{rev}.origin.asn.cymru.com"
        ans = dns.resolver.resolve(q, "TXT", lifetime=4)
        parts = str(ans[0]).strip('"').split("|")
        # parts: ASN | prefix | country | registry | allocated
        asn = parts[0].strip()
        # Now get the org name
        ans2 = dns.resolver.resolve(f"AS{asn}.asn.cymru.com", "TXT", lifetime=4)
        org_parts = str(ans2[0]).strip('"').split("|")
        return {
            "ip": ip,
            "asn": int(asn) if asn.isdigit() else asn,
            "prefix": parts[1].strip() if len(parts) > 1 else None,
            "country": parts[2].strip() if len(parts) > 2 else None,
            "registry": parts[3].strip() if len(parts) > 3 else None,
            "org": org_parts[4].strip() if len(org_parts) >= 5 else None,
        }
    except Exception as e:
        return {"ip": ip, "error": str(e)}


# ---------------- GeoIP via free public API ----------------
async def ip_geo(ip: str) -> Dict[str, Any]:
    """Geolocate an IP. Uses ip-api.com free tier (45 req/min)."""
    async with httpx.AsyncClient(timeout=8.0) as c:
        try:
            r = await c.get(f"http://ip-api.com/json/{ip}",
                            params={"fields": "status,country,regionName,city,lat,lon,isp,as,org,query"})
            data = r.json()
            return data if data.get("status") == "success" else {"error": data.get("message", "geo failed"), "ip": ip}
        except Exception as e:
            return {"ip": ip, "error": str(e)}


# ---------------- Reverse DNS ----------------
def reverse_dns(ip: str) -> Dict[str, Any]:
    try:
        host, _, _ = socket.gethostbyaddr(ip)
        return {"ip": ip, "ptr": host}
    except Exception as e:
        return {"ip": ip, "error": str(e)}


# ---------------- MTR-style rolling probe ----------------
async def mtr_continuous(host: str, cycles: int = 10, max_hops: int = 20) -> Dict[str, Any]:
    """Run traceroute multiple times to get jitter/loss per hop.
    Linux/Mac: prefer mtr binary if present; else parse multiple traceroutes.
    """
    osn = detect_os()
    # Try real mtr first
    if osn != "windows":
        rc, out, err = run(["mtr", "-r", "-c", str(cycles), "-n", "--no-dns", host], timeout=120)
        if rc == 0 and out:
            return {"engine": "mtr", "target": host, "raw": out, "hops": _parse_mtr(out)}
    # Fallback: aggregate across N traceroutes
    return await _fallback_mtr(host, cycles, max_hops)


def _parse_mtr(text: str) -> List[Dict]:
    hops = []
    for line in text.splitlines():
        m = re.match(r"\s*\d+\.\|--\s+(\S+)\s+([\d.]+)%\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", line)
        if m:
            hops.append({"host": m.group(1), "loss_pct": float(m.group(2)),
                         "snt": int(m.group(3)), "last_ms": float(m.group(4)),
                         "avg_ms": float(m.group(5)), "best_ms": float(m.group(6)),
                         "worst_ms": float(m.group(7)), "stdev_ms": float(m.group(8))})
    return hops


async def _fallback_mtr(host: str, cycles: int, max_hops: int) -> Dict[str, Any]:
    osn = detect_os()
    cmd = (["tracert", "-h", str(max_hops), "-d", host] if osn == "windows"
           else ["traceroute", "-n", "-w", "2", "-q", "1", "-m", str(max_hops), host])
    runs: List[List[Dict]] = []
    for _ in range(cycles):
        rc, out, _ = run(cmd, timeout=45)
        runs.append(_parse_trace(out))
    # Aggregate by hop index
    max_len = max((len(r) for r in runs), default=0)
    agg = []
    for i in range(max_len):
        ips = [r[i]["ip"] for r in runs if i < len(r) and r[i].get("ip")]
        rtts = [r[i]["rtt_ms"] for r in runs if i < len(r) and r[i].get("rtt_ms") is not None]
        agg.append({
            "hop": i + 1,
            "ips_seen": list(set(ips)),
            "samples": len(rtts),
            "loss_pct": round(100 * (cycles - len(rtts)) / cycles, 1) if cycles else 0,
            "avg_ms": round(statistics.mean(rtts), 2) if rtts else None,
            "stdev_ms": round(statistics.stdev(rtts), 2) if len(rtts) > 1 else None,
        })
    return {"engine": "fallback", "target": host, "hops": agg}


def _parse_trace(out: str) -> List[Dict]:
    parsed = []
    for line in out.splitlines():
        m = re.match(r"\s*(\d+)\s+(\S+)\s+\(?([\d.:a-fA-F]+)?\)?\s*([\d.]+)\s*ms", line)
        if m:
            parsed.append({"hop": int(m.group(1)), "host": m.group(2),
                           "ip": m.group(3) or m.group(2),
                           "rtt_ms": float(m.group(4))})
        else:
            m2 = re.match(r"\s*(\d+)\s+\*", line)
            if m2: parsed.append({"hop": int(m2.group(1)), "host": "*", "ip": None, "rtt_ms": None})
    return parsed


# ---------------- Anycast detection ----------------
async def anycast_detect(host: str) -> Dict[str, Any]:
    """Compare DNS resolutions across multiple resolvers; differing IPs hint at anycast/CDN."""
    resolvers = {"cloudflare": "1.1.1.1", "google": "8.8.8.8",
                 "quad9": "9.9.9.9", "opendns": "208.67.222.222"}
    seen: Dict[str, List[str]] = {}
    for name, rip in resolvers.items():
        try:
            r = dns.resolver.Resolver(); r.nameservers = [rip]; r.lifetime = 4
            seen[name] = sorted(a.to_text() for a in r.resolve(host, "A"))
        except Exception as e:
            seen[name] = [f"err:{type(e).__name__}"]
    unique_sets = {tuple(v) for v in seen.values() if not any(s.startswith("err:") for s in v)}
    return {
        "host": host,
        "by_resolver": seen,
        "distinct_answer_sets": len(unique_sets),
        "likely_anycast_or_cdn": len(unique_sets) > 1,
    }