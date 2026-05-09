"""Reconnaissance: scanning, banners, fingerprinting, WAF detect."""
import re
import socket
from typing import Dict, Any, List
import nmap
import httpx

COMMON_PORTS = [21, 22, 23, 25, 53, 80, 110, 143, 443, 445, 587, 993, 995,
                3000, 3306, 3389, 5432, 5900, 6379, 8000, 8080, 8443, 9000, 27017]

# === existing functions kept ===
def quick_scan(target: str, ports: str = "1-1024") -> Dict[str, Any]:
    nm = nmap.PortScanner()
    try: nm.scan(target, ports, arguments="-sT -T4 --max-retries 1")
    except Exception as e: return {"error": str(e)}
    out: List[Dict] = []
    for h in nm.all_hosts():
        for proto in nm[h].all_protocols():
            for port, info in nm[h][proto].items():
                out.append({"host": h, "port": port, "proto": proto,
                            "state": info["state"], "service": info.get("name", ""),
                            "product": info.get("product", ""), "version": info.get("version", "")})
    return {"target": target, "open": [p for p in out if p["state"] == "open"], "all": out}


def banner_grab(host: str, port: int, timeout: float = 3.0) -> Dict[str, Any]:
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            s.settimeout(timeout)
            if port in (80, 8000, 8080, 8443):
                s.sendall(f"GET / HTTP/1.0\r\nHost: {host}\r\n\r\n".encode())
            data = s.recv(2048)
        return {"host": host, "port": port, "banner": data.decode(errors="replace")[:500]}
    except Exception as e:
        return {"host": host, "port": port, "error": str(e)}


def common_port_sweep(target: str) -> Dict[str, Any]:
    open_ports = []
    for p in COMMON_PORTS:
        try:
            with socket.create_connection((target, p), timeout=0.8): open_ports.append(p)
        except: pass
    return {"target": target, "open_ports": open_ports}


# === NEW: tech fingerprinting ===
TECH_PATTERNS = {
    "wordpress": [r"wp-content", r"wp-includes", r"WordPress"],
    "drupal": [r"Drupal\.settings", r"sites/default/files"],
    "django": [r"csrfmiddlewaretoken", r"__admin"],
    "rails": [r"X-Powered-By:.*Phusion", r"_session_id"],
    "express": [r"X-Powered-By: Express"],
    "nginx": [r"Server: nginx"],
    "apache": [r"Server: Apache"],
    "iis": [r"Server: Microsoft-IIS"],
    "cloudflare": [r"Server: cloudflare", r"cf-ray"],
    "akamai": [r"akamai", r"X-Akamai"],
    "fastly": [r"X-Served-By: cache.*fastly"],
    "react": [r"_next/", r"data-reactroot"],
    "vue": [r"data-v-[0-9a-f]{6,}"],
    "next.js": [r"__NEXT_DATA__", r"/_next/static"],
    "graphql": [r"graphql", r"_GraphQL_"],
}


async def fingerprint_stack(url: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10.0, verify=False, follow_redirects=True) as c:
        try: r = await c.get(url)
        except Exception as e: return {"url": url, "error": str(e)}
    body = r.text[:50000]
    headers_blob = "\n".join(f"{k}: {v}" for k, v in r.headers.items())
    blob = headers_blob + "\n" + body
    detected = []
    for tech, patterns in TECH_PATTERNS.items():
        if any(re.search(p, blob, re.IGNORECASE) for p in patterns):
            detected.append(tech)
    return {"url": url, "status": r.status_code, "detected": detected,
            "server": r.headers.get("server", ""), "powered_by": r.headers.get("x-powered-by", "")}


WAF_SIGNATURES = {
    "cloudflare": ["cf-ray", "__cf_bm", "cloudflare"],
    "akamai": ["akamai", "akamaighost"],
    "aws_waf": ["awselb", "x-amzn-requestid"],
    "imperva": ["incap_ses", "visid_incap"],
    "sucuri": ["x-sucuri", "sucuri/cloudproxy"],
    "f5_bigip": ["bigip", "x-wa-info"],
    "modsecurity": ["mod_security", "modsecurity"],
}


async def waf_detect(url: str) -> Dict[str, Any]:
    """Send a benign + a suspicious request; check for WAF block patterns."""
    payloads = ["", "?id=1' OR '1'='1", "?x=<script>alert(1)</script>"]
    detected: set = set()
    statuses = []
    async with httpx.AsyncClient(timeout=10.0, verify=False, follow_redirects=False) as c:
        for p in payloads:
            try:
                r = await c.get(url + p)
                blob = " ".join(f"{k}:{v}" for k, v in r.headers.items()).lower() + " " + r.text[:2000].lower()
                statuses.append({"payload": p[:30], "status": r.status_code})
                for waf, sigs in WAF_SIGNATURES.items():
                    if any(s in blob for s in sigs): detected.add(waf)
                if r.status_code in (403, 406, 419, 429, 503): statuses[-1]["blocked_likely"] = True
            except Exception as e:
                statuses.append({"payload": p[:30], "error": str(e)})
    return {"url": url, "wafs_detected": sorted(detected), "responses": statuses}