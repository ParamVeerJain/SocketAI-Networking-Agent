"""Subdomain enumeration via crt.sh + DNS bruteforce against a small wordlist."""
import asyncio
import os
from typing import Dict, Any, List, Set
import dns.resolver
import httpx

DEFAULT_WORDLIST = [
    "www", "mail", "ftp", "api", "dev", "staging", "test", "admin", "blog",
    "shop", "app", "m", "mobile", "vpn", "remote", "portal", "secure", "login",
    "auth", "sso", "git", "gitlab", "github", "jenkins", "ci", "cd", "build",
    "monitor", "grafana", "prometheus", "kibana", "elastic", "db", "database",
    "mysql", "postgres", "redis", "mongo", "queue", "rabbitmq", "kafka",
    "internal", "intranet", "office", "hr", "wiki", "docs", "support", "help",
    "static", "cdn", "assets", "img", "images", "media", "files", "upload",
    "ws", "websocket", "stream", "live", "chat", "demo", "beta", "alpha",
    "preprod", "uat", "qa", "old", "new", "v1", "v2", "v3", "graphql",
]


async def from_crtsh(domain: str) -> Set[str]:
    url = f"https://crt.sh/?q=%25.{domain}&output=json"
    async with httpx.AsyncClient(timeout=15.0) as c:
        try:
            r = await c.get(url); data = r.json()
        except Exception:
            return set()
    out = set()
    for row in data:
        for n in row.get("name_value", "").split("\n"):
            n = n.strip().lower().lstrip("*.")
            if n.endswith(domain): out.add(n)
    return out


def _resolve_one(name: str) -> str | None:
    try:
        ans = dns.resolver.resolve(name, "A", lifetime=2.5)
        return str(ans[0])
    except Exception:
        return None


async def from_brute(domain: str, wordlist: List[str], concurrency: int = 30) -> Dict[str, str]:
    sem = asyncio.Semaphore(concurrency)
    results: Dict[str, str] = {}
    loop = asyncio.get_running_loop()

    async def one(prefix):
        host = f"{prefix}.{domain}"
        async with sem:
            ip = await loop.run_in_executor(None, _resolve_one, host)
            if ip: results[host] = ip
    await asyncio.gather(*[one(w) for w in wordlist])
    return results


async def enumerate_subdomains(domain: str, wordlist_limit: int = None) -> Dict[str, Any]:
    limit = wordlist_limit or int(os.getenv("SUBDOMAIN_WORDLIST_LIMIT", "200"))
    wordlist = DEFAULT_WORDLIST[:limit]
    crt_set, brute_map = await asyncio.gather(
        from_crtsh(domain), from_brute(domain, wordlist))
    all_names = sorted(set(brute_map.keys()) | crt_set)
    return {
        "domain": domain,
        "total": len(all_names),
        "from_ct_logs": sorted(crt_set),
        "from_brute": brute_map,
        "all": all_names[:500],
    }