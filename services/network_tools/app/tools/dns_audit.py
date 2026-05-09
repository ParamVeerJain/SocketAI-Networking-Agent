"""Full DNS audit and propagation tracking."""
import dns.resolver
from typing import Dict, Any, List

PUBLIC_RESOLVERS = {
    "cloudflare": "1.1.1.1", "google": "8.8.8.8",
    "quad9": "9.9.9.9", "opendns": "208.67.222.222",
}


def full_audit(domain: str) -> Dict[str, Any]:
    record_types = ["A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA", "CAA"]
    out: Dict[str, Any] = {"domain": domain, "records": {}}
    for rt in record_types:
        try:
            ans = dns.resolver.resolve(domain, rt, lifetime=4)
            out["records"][rt] = [r.to_text() for r in ans]
        except Exception as e:
            out["records"][rt] = {"error": type(e).__name__}
    return out


def propagation_check(domain: str, record_type: str = "A") -> Dict[str, Any]:
    """Query multiple public resolvers; return per-resolver answers."""
    results: Dict[str, Any] = {}
    for name, ip in PUBLIC_RESOLVERS.items():
        r = dns.resolver.Resolver()
        r.nameservers = [ip]; r.lifetime = 4
        try:
            ans = r.resolve(domain, record_type)
            results[name] = [a.to_text() for a in ans]
        except Exception as e:
            results[name] = {"error": type(e).__name__}
    consistent = len({tuple(sorted(v)) for v in results.values() if isinstance(v, list)}) <= 1
    return {"domain": domain, "type": record_type, "by_resolver": results, "consistent": consistent}