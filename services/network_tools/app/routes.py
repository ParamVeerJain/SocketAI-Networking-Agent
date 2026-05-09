from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

from app.tools import (command, process, connectivity, recon, dns_audit,
                       http_fuzzer, topology, bandwidth, api_tester,
                       path, tls, dns_security, subdomain, security_headers,
                       jwt_tools, performance, packet)

router = APIRouter()

# ==================== Connectivity / path ====================
class HostReq(BaseModel): host: str
class HostPort(BaseModel): host: str; port: int
class HostCount(BaseModel): host: str; count: int = 5

@router.post("/conn/ping")
async def _ping(r: HostCount): return connectivity.smart_ping(r.host, r.count)
@router.post("/conn/traceroute")
async def _trace(r: HostReq): return connectivity.smart_traceroute(r.host)
@router.post("/conn/mtu")
async def _mtu(r: HostReq): return connectivity.mtu_path_discover(r.host)
@router.post("/conn/dualstack")
async def _ds(r: HostReq): return connectivity.dual_stack_check(r.host)
@router.post("/conn/tcp")
async def _tcp(r: HostPort): return connectivity.tcp_connect_test(r.host, r.port)

class IpReq(BaseModel): ip: str
@router.post("/path/asn")
async def _asn(r: IpReq): return path.asn_lookup(r.ip)
@router.post("/path/geo")
async def _geo(r: IpReq): return await path.ip_geo(r.ip)
@router.post("/path/reverse_dns")
async def _rev(r: IpReq): return path.reverse_dns(r.ip)
class MtrReq(BaseModel): host: str; cycles: int = 10
@router.post("/path/mtr")
async def _mtr(r: MtrReq): return await path.mtr_continuous(r.host, r.cycles)
@router.post("/path/anycast")
async def _anycast(r: HostReq): return await path.anycast_detect(r.host)

# ==================== DNS ====================
class DomainReq(BaseModel): domain: str; record_type: str = "A"
@router.post("/dns/audit")
async def _da(r: DomainReq): return dns_audit.full_audit(r.domain)
@router.post("/dns/propagation")
async def _dp(r: DomainReq): return dns_audit.propagation_check(r.domain, r.record_type)
@router.post("/dns/dnssec")
async def _dnssec(r: DomainReq): return dns_security.dnssec_validate(r.domain)
class EmailAuthReq(BaseModel): domain: str; selectors: Optional[List[str]] = None
@router.post("/dns/email_auth")
async def _ea(r: EmailAuthReq): return dns_security.email_auth(r.domain, r.selectors)

# ==================== TLS ====================
class TlsReq(BaseModel): host: str; port: int = 443
@router.post("/tls/inspect")
async def _tls_i(r: TlsReq): return tls.tls_inspect(r.host, r.port)
@router.post("/tls/vuln")
async def _tls_v(r: TlsReq): return tls.tls_vuln_check(r.host, r.port)
class CtReq(BaseModel): domain: str; limit: int = 50
@router.post("/tls/ct_logs")
async def _ct(r: CtReq): return await tls.ct_log_search(r.domain, r.limit)

# ==================== Recon ====================
class ScanReq(BaseModel): target: str; ports: str = "1-1024"
@router.post("/recon/scan")
async def _scan(r: ScanReq): return recon.quick_scan(r.target, r.ports)
@router.post("/recon/sweep")
async def _sweep(r: HostReq): return recon.common_port_sweep(r.host)
class BannerReq(BaseModel): host: str; port: int
@router.post("/recon/banner")
async def _banner(r: BannerReq): return recon.banner_grab(r.host, r.port)
class UrlReq(BaseModel): url: str
@router.post("/recon/fingerprint")
async def _fp(r: UrlReq): return await recon.fingerprint_stack(r.url)
@router.post("/recon/waf")
async def _waf(r: UrlReq): return await recon.waf_detect(r.url)
class SubReq(BaseModel): domain: str; limit: int = 200
@router.post("/recon/subdomains")
async def _sub(r: SubReq): return await subdomain.enumerate_subdomains(r.domain, r.limit)

# ==================== HTTP / API ====================
class FuzzReq(BaseModel): base: str; paths: Optional[List[str]] = None; test_bypass: bool = True
@router.post("/http/fuzz")
async def _fz(r: FuzzReq): return await http_fuzzer.fuzz_endpoints(r.base, r.paths, r.test_bypass)
class RateReq(BaseModel): url: str; n: int = 50; concurrency: int = 10
@router.post("/http/ratelimit")
async def _rl(r: RateReq): return await http_fuzzer.rate_limit_probe(r.url, r.n, r.concurrency)
class ReqOne(BaseModel):
    method: str; url: str; headers: Optional[Dict] = None
    json_body: Optional[Dict] = None; data: Optional[str] = None
@router.post("/http/request")
async def _one(r: ReqOne):
    return await http_fuzzer.smart_request(r.method, r.url, r.headers, r.json_body, r.data)
@router.post("/http/security_headers")
async def _sh(r: UrlReq): return await security_headers.security_headers_audit(r.url)
class CorsReq(BaseModel): url: str; origin: str = "https://evil.example"
@router.post("/http/cors")
async def _cors(r: CorsReq): return await security_headers.cors_test(r.url, r.origin)
class JwtReq(BaseModel): token: str; wordlist: Optional[List[str]] = None
@router.post("/http/jwt")
async def _jwt(r: JwtReq): return jwt_tools.jwt_inspect(r.token)
@router.post("/http/jwt_brute")
async def _jbrute(r: JwtReq):
    wl = r.wordlist or ["secret", "password", "key", "admin", "jwt", "secret123", "changeme"]
    return jwt_tools.jwt_brute_hs256(r.token, wl)

# ==================== Performance ====================
@router.post("/perf/timing")
async def _tim(r: UrlReq): return await performance.http_timing_breakdown(r.url)
class BwReq(BaseModel): url: str; max_bytes: int = 10_000_000; max_seconds: int = 10
@router.post("/perf/bandwidth")
async def _bw(r: BwReq): return await performance.bandwidth_estimate(r.url, r.max_bytes, r.max_seconds)
class JitReq(BaseModel): host: str; count: int = 30
@router.post("/perf/jitter")
async def _jit(r: JitReq): return await performance.jitter_measure(r.host, r.count)
class FcstReq(BaseModel): samples: List[Dict]; capacity_mbps: float; horizon_steps: int = 24
@router.post("/perf/forecast")
async def _fcst(r: FcstReq): return bandwidth.forecast_saturation(r.samples, r.capacity_mbps, r.horizon_steps)

# ==================== Packet ====================
class PktReq(BaseModel): iface: Optional[str] = None; bpf_filter: str = "tcp"; seconds: int = 5
@router.post("/packet/capture")
async def _pkt(r: PktReq): return packet.capture(r.iface, r.bpf_filter, r.seconds)
@router.post("/packet/retrans")
async def _retr(r: PktReq): return packet.retransmission_analyze(r.iface, r.seconds)

# ==================== Local system ====================
@router.get("/process/list")
async def _pl(): return {"processes": process.list_processes_with_endpoints()}
@router.get("/process/health")
async def _ph(): return process.system_health()
@router.get("/system/routes")
async def _rt(): return process.routing_table()
@router.get("/system/arp")
async def _ar(): return process.arp_table()
@router.get("/system/listening")
async def _ls(): return process.listening_sockets()
@router.get("/system/firewall")
async def _fw(): return process.firewall_rules()
@router.get("/system/interfaces")
async def _if(): return process.interface_stats()
@router.get("/system/wifi")
async def _wf(): return process.wifi_scan()

# ==================== Command ====================
class RunCmd(BaseModel): argv: List[str]; timeout: int = 30
@router.post("/command/run")
async def _rc(r: RunCmd):
    rc, out, err = command.run(r.argv, r.timeout)
    return {"rc": rc, "stdout": out, "stderr": err, "os": command.detect_os()}

# ==================== Topology ====================
class TopoReq(BaseModel): nodes: List[Dict]; edges: List[Dict]
@router.post("/topology/analyze")
async def _topo(r: TopoReq): return topology.build(r.nodes, r.edges)

# ==================== API collection runner ====================
class CollReq(BaseModel): steps: List[Dict]
@router.post("/api/collection")
async def _coll(r: CollReq): return await api_tester.run_collection(r.steps)