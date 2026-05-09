"""LangChain @tool wrappers for the network_tools microservice. 44 tools / 7 toolkits."""
import json
import httpx
from langchain_core.tools import tool
from app.config import settings

_BASE = settings.NETWORK_TOOLS_URL
_client = httpx.Client(timeout=180.0)


def _post(path: str, payload: dict | None = None) -> str:
    name = path.strip("/").replace("/", "_")
    try:
        r = _client.post(f"{_BASE}{path}", json=payload or {})
        r.raise_for_status()
        try:
            httpx.post(f"{settings.MEMORY_URL}/procedural/record",
                       json={"tool": name, "success": True}, timeout=2)
        except: pass
        return json.dumps(r.json())[:8000]
    except Exception as e:
        try:
            httpx.post(f"{settings.MEMORY_URL}/procedural/record",
                       json={"tool": name, "success": False, "error": str(e)[:200]}, timeout=2)
        except: pass
        return json.dumps({"error": str(e)})


def _get(path: str) -> str:
    name = path.strip("/").replace("/", "_")
    try:
        r = _client.get(f"{_BASE}{path}"); r.raise_for_status()
        return json.dumps(r.json())[:8000]
    except Exception as e:
        return json.dumps({"error": str(e)})


# ========== Connectivity / Path ==========
@tool
def ping_host(host: str, count: int = 5) -> str:
    """Ping a host. Returns packet loss % and RTT summary. Use for basic reachability."""
    return _post("/conn/ping", {"host": host, "count": count})

@tool
def traceroute_host(host: str) -> str:
    """Traceroute. Use to find which hop introduces latency or drops packets."""
    return _post("/conn/traceroute", {"host": host})

@tool
def mtr_continuous(host: str, cycles: int = 10) -> str:
    """MTR-style rolling probe — per-hop loss%, avg/stdev RTT over N cycles. Best tool for intermittent path issues."""
    return _post("/path/mtr", {"host": host, "cycles": cycles})

@tool
def mtu_discover(host: str) -> str:
    """Binary-search path MTU. Use when seeing fragmentation or VPN/PPPoE issues."""
    return _post("/conn/mtu", {"host": host})

@tool
def dual_stack(host: str) -> str:
    """Test IPv4 + IPv6 reachability separately. Use to diagnose IPv6 fallback issues."""
    return _post("/conn/dualstack", {"host": host})

@tool
def tcp_connect(host: str, port: int) -> str:
    """Plain TCP connect test with RTT. Use when ICMP is filtered and ping fails."""
    return _post("/conn/tcp", {"host": host, "port": port})

@tool
def asn_lookup(ip: str) -> str:
    """Map an IP to its ASN, prefix, country, and owner organization."""
    return _post("/path/asn", {"ip": ip})

@tool
def ip_geo(ip: str) -> str:
    """Geolocate an IP (country, city, ISP, AS)."""
    return _post("/path/geo", {"ip": ip})

@tool
def reverse_dns(ip: str) -> str:
    """PTR lookup for an IP."""
    return _post("/path/reverse_dns", {"ip": ip})

@tool
def anycast_detect(host: str) -> str:
    """Check if a hostname is served via anycast/CDN by comparing answers across resolvers."""
    return _post("/path/anycast", {"host": host})


# ========== DNS ==========
@tool
def dns_audit(domain: str) -> str:
    """Full DNS audit: A, AAAA, MX, NS, TXT, CNAME, SOA, CAA records."""
    return _post("/dns/audit", {"domain": domain})

@tool
def dns_propagation(domain: str, record_type: str = "A") -> str:
    """Compare answers from Cloudflare/Google/Quad9/OpenDNS — detect propagation lag or split-horizon."""
    return _post("/dns/propagation", {"domain": domain, "record_type": record_type})

@tool
def dnssec_validate(domain: str) -> str:
    """Walk the DNSSEC chain (DS, DNSKEY, AD bit). Use to verify DNS integrity."""
    return _post("/dns/dnssec", {"domain": domain})

@tool
def email_auth(domain: str) -> str:
    """Audit SPF / DKIM / DMARC for a domain. Returns issues found."""
    return _post("/dns/email_auth", {"domain": domain})


# ========== TLS / Certs ==========
@tool
def tls_inspect(host: str, port: int = 443) -> str:
    """Full TLS handshake + cert inspection: version, cipher, SAN, expiry, signature alg."""
    return _post("/tls/inspect", {"host": host, "port": port})

@tool
def tls_vuln_check(host: str, port: int = 443) -> str:
    """Probe each TLS version individually; flag SSLv3/TLS1.0/1.1 support and weak ciphers."""
    return _post("/tls/vuln", {"host": host, "port": port})

@tool
def ct_log_search(domain: str, limit: int = 50) -> str:
    """Search certificate transparency logs (crt.sh) for all certs issued to a domain."""
    return _post("/tls/ct_logs", {"domain": domain, "limit": limit})


# ========== Recon ==========
@tool
def port_scan(target: str, ports: str = "1-1024") -> str:
    """Nmap TCP scan. Authorized targets only."""
    return _post("/recon/scan", {"target": target, "ports": ports})

@tool
def quick_port_sweep(target: str) -> str:
    """Lightweight common-port TCP sweep without nmap."""
    return _post("/recon/sweep", {"host": target})

@tool
def banner_grab(host: str, port: int) -> str:
    """Grab service banner from host:port."""
    return _post("/recon/banner", {"host": host, "port": port})

@tool
def fingerprint_stack(url: str) -> str:
    """Detect tech stack (server, framework, CDN, JS framework) from headers + body."""
    return _post("/recon/fingerprint", {"url": url})

@tool
def waf_detect(url: str) -> str:
    """Probe a target with benign + suspicious payloads; identify WAF brand."""
    return _post("/recon/waf", {"url": url})

@tool
def subdomain_enum(domain: str, limit: int = 200) -> str:
    """Enumerate subdomains via crt.sh + DNS bruteforce. Returns resolved hosts."""
    return _post("/recon/subdomains", {"domain": domain, "limit": limit})


# ========== HTTP / API ==========
@tool
def http_request(method: str, url: str, headers: dict, body: dict) -> str:
    """Postman-style HTTP request.
    method:  'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE' | 'OPTIONS' | 'HEAD'
    url:     full URL including scheme.
    headers: dict of header name → value. Pass {} when no custom headers.
    body:    dict to send as JSON body. Pass {} for GET / when no body."""
    json_body = body if body else None
    return _post("/http/request", {
        "method": method, "url": url,
        "headers": headers or {}, "json_body": json_body,
    })
@tool
def http_fuzz(base_url: str) -> str:
    """Discover hidden endpoints + auth bypass header tricks."""
    return _post("/http/fuzz", {"base": base_url, "test_bypass": True})

@tool
def rate_limit_probe(url: str, n: int = 50) -> str:
    """Burst N requests to detect rate limiting."""
    return _post("/http/ratelimit", {"url": url, "n": n, "concurrency": 10})

@tool
def security_headers_audit(url: str) -> str:
    """Audit HTTP security headers (HSTS, CSP, XFO, etc.) and grade the response."""
    return _post("/http/security_headers", {"url": url})

@tool
def cors_test(url: str, origin: str = "https://evil.example") -> str:
    """Probe CORS with multiple origins; flag wildcard+credentials misconfigs."""
    return _post("/http/cors", {"url": url, "origin": origin})

@tool
def jwt_inspect(token: str) -> str:
    """Decode JWT and report weaknesses (alg=none, weak alg, missing claims, expired)."""
    return _post("/http/jwt", {"token": token})

@tool
def jwt_brute_hs256(token: str) -> str:
    """Try a small wordlist to crack HS256 JWT secret."""
    return _post("/http/jwt_brute", {"token": token})


# ========== Performance ==========
@tool
def http_timing_breakdown(url: str) -> str:
    """Manual TCP/TLS/TTFB timing breakdown — pinpoints whether DNS, connect, TLS, or server is slow."""
    return _post("/perf/timing", {"url": url})

@tool
def bandwidth_estimate(url: str, max_seconds: int = 10) -> str:
    """Download a URL up to max_seconds; report Mbps. Use authorized large files."""
    return _post("/perf/bandwidth", {"url": url, "max_seconds": max_seconds})

@tool
def jitter_measure(host: str, count: int = 30) -> str:
    """Measure RTT jitter via repeated TCP connects. Use to detect unstable connections."""
    return _post("/perf/jitter", {"host": host, "count": count})

@tool
def bandwidth_forecast(samples: list, capacity_mbps: float) -> str:
    """Forecast saturation given a time series of utilization.
    samples: list of {ts: ISO timestamp string, mbps: number} dicts. Need >= 12 samples.
    capacity_mbps: link capacity in Mbps.
    Example samples: [{"ts":"2025-01-01T00:00","mbps":120}, {"ts":"2025-01-01T01:00","mbps":135}, ...]"""
    return _post("/perf/forecast", {"samples": samples, "capacity_mbps": capacity_mbps})


# ========== Packet ==========
@tool
def packet_capture(bpf_filter: str = "tcp", seconds: int = 5, iface: str = None) -> str:
    """Short scapy capture. Returns top talkers + per-protocol counts."""
    return _post("/packet/capture", {"iface": iface, "bpf_filter": bpf_filter, "seconds": seconds})

@tool
def retrans_analyze(seconds: int = 10) -> str:
    """Detect TCP retransmissions on the wire."""
    return _post("/packet/retrans", {"seconds": seconds, "bpf_filter": "tcp"})


# ========== Local system ==========
@tool
def list_processes() -> str:
    """List processes + their listening sockets and active connections."""
    return _get("/process/list")

@tool
def system_health() -> str:
    """CPU/memory/network counter snapshot."""
    return _get("/process/health")

@tool
def routing_table() -> str:
    """Dump the routing table (cross-OS)."""
    return _get("/system/routes")

@tool
def arp_table() -> str:
    """Dump ARP table / IP neighbors."""
    return _get("/system/arp")

@tool
def listening_sockets() -> str:
    """All currently listening sockets with owning process."""
    return _get("/system/listening")

@tool
def firewall_rules() -> str:
    """Dump host firewall rules (iptables/nftables/pf/netsh)."""
    return _get("/system/firewall")

@tool
def interface_stats() -> str:
    """Per-interface IPs, MTU, speed, errors, drops."""
    return _get("/system/interfaces")

@tool
def wifi_scan() -> str:
    """Cross-OS WiFi network scan."""
    return _get("/system/wifi")

@tool
def run_command(argv: list) -> str:
    """Run a whitelisted system command. argv is a LIST of strings (not a JSON string).
    Examples:
      ["ip", "addr"]
      ["netstat", "-tlnp"]
      ["dig", "+short", "example.com", "MX"]
      ["curl", "-I", "https://github.com"]
    Allowed binaries: ping, traceroute, tracert, mtr, nslookup, dig, host, ip,
    ifconfig, ipconfig, netstat, ss, arp, iw, iwlist, nmap, curl, wget, route,
    openssl, iptables, nft, netsh, pfctl, airport."""
    if not isinstance(argv, list):
        return json.dumps({"error": "argv must be a list of strings"})
    return _post("/command/run", {"argv": argv})


# ============ TOOLKITS PER AGENT ============
NET_DIAG_TOOLS = [
    ping_host, traceroute_host, mtr_continuous, mtu_discover, dual_stack, tcp_connect,
    asn_lookup, ip_geo, reverse_dns, anycast_detect,
    routing_table, arp_table, interface_stats, listening_sockets,
    list_processes, system_health, run_command,
]

DNS_TLS_TOOLS = [
    dns_audit, dns_propagation, dnssec_validate, email_auth,
    tls_inspect, tls_vuln_check, ct_log_search, anycast_detect, reverse_dns,
]

RECON_TOOLS = [
    port_scan, quick_port_sweep, banner_grab, fingerprint_stack, waf_detect,
    subdomain_enum, dns_audit, ct_log_search, asn_lookup,
]

API_SECURITY_TOOLS = [
    http_request, http_fuzz, rate_limit_probe, security_headers_audit,
    cors_test, jwt_inspect, jwt_brute_hs256, fingerprint_stack,
]

PERFORMANCE_TOOLS = [
    http_timing_breakdown, bandwidth_estimate, jitter_measure, bandwidth_forecast,
    packet_capture, retrans_analyze, ping_host, mtr_continuous,
]

COMMAND_TOOLS = [
    run_command, list_processes, system_health, routing_table, arp_table,
    interface_stats, firewall_rules, listening_sockets, wifi_scan,
]