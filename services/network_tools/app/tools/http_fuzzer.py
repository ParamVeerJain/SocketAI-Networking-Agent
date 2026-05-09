"""HTTP endpoint fuzzer + API tester (Postman-on-steroids)."""
import asyncio
import time
import httpx
from typing import Dict, Any, List, Optional


COMMON_PATHS = [
    "/", "/api", "/api/v1", "/api/v2", "/health", "/healthz", "/status",
    "/admin", "/login", "/auth", "/users", "/user", "/me", "/config",
    "/.env", "/.git/config", "/swagger", "/docs", "/openapi.json",
    "/metrics", "/debug", "/console", "/graphql", "/.well-known/security.txt",
]
AUTH_BYPASS_HEADERS = [
    {"X-Forwarded-For": "127.0.0.1"},
    {"X-Original-URL": "/admin"},
    {"X-Rewrite-URL": "/admin"},
    {"Authorization": "Bearer null"},
]


async def _probe(client: httpx.AsyncClient, url: str, headers: dict | None = None) -> Dict:
    t0 = time.perf_counter()
    try:
        r = await client.get(url, headers=headers or {}, follow_redirects=False)
        return {"url": url, "status": r.status_code, "len": len(r.content),
                "ms": round((time.perf_counter() - t0) * 1000, 1),
                "server": r.headers.get("server", ""),
                "ct": r.headers.get("content-type", "")}
    except Exception as e:
        return {"url": url, "error": str(e)[:100]}


async def fuzz_endpoints(base: str, paths: Optional[List[str]] = None,
                         test_bypass: bool = True) -> Dict[str, Any]:
    paths = paths or COMMON_PATHS
    base = base.rstrip("/")
    findings = {"discovered": [], "auth_bypass_signals": []}
    async with httpx.AsyncClient(timeout=8.0, verify=False) as c:
        results = await asyncio.gather(*[_probe(c, base + p) for p in paths])
        findings["discovered"] = [r for r in results if "error" not in r and r.get("status", 0) < 500]
        if test_bypass:
            for path in ("/admin", "/api/admin"):
                for h in AUTH_BYPASS_HEADERS:
                    r = await _probe(c, base + path, h)
                    if "error" not in r and r.get("status") in (200, 301, 302):
                        findings["auth_bypass_signals"].append({"path": path, "headers": h, **r})
    return findings


async def rate_limit_probe(url: str, n: int = 50, concurrency: int = 10) -> Dict[str, Any]:
    """Burst requests; detect if/when rate limiting kicks in."""
    sem = asyncio.Semaphore(concurrency)
    results = []
    async with httpx.AsyncClient(timeout=5.0, verify=False) as c:
        async def one(i):
            async with sem:
                t0 = time.perf_counter()
                try:
                    r = await c.get(url)
                    return {"i": i, "status": r.status_code,
                            "ms": round((time.perf_counter() - t0) * 1000, 1),
                            "retry_after": r.headers.get("retry-after")}
                except Exception as e: return {"i": i, "error": str(e)[:80]}
        results = await asyncio.gather(*[one(i) for i in range(n)])
    rate_limited = [r for r in results if r.get("status") == 429]
    return {"total": n, "rate_limited": len(rate_limited),
            "first_429_at": rate_limited[0]["i"] if rate_limited else None,
            "results": results}


async def smart_request(method: str, url: str, headers: dict | None = None,
                        json_body: dict | None = None, data: str | None = None) -> Dict:
    """Postman-style single-shot tester with timing + size."""
    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=20.0, verify=False) as c:
        try:
            r = await c.request(method, url, headers=headers, json=json_body, content=data)
            body = r.text[:5000]
            return {"status": r.status_code, "ms": round((time.perf_counter()-t0)*1000, 1),
                    "headers": dict(r.headers), "body_preview": body, "len": len(r.content)}
        except Exception as e:
            return {"error": str(e)}