"""HTTP security header audit + CORS misconfig detector."""
import httpx
from typing import Dict, Any, List


SECURITY_HEADERS = {
    "strict-transport-security": "Forces HTTPS — should include max-age >= 15768000",
    "content-security-policy": "Mitigates XSS — must be present and not 'unsafe-*'",
    "x-frame-options": "Clickjacking protection — DENY or SAMEORIGIN",
    "x-content-type-options": "MIME sniffing — must be 'nosniff'",
    "referrer-policy": "Controls Referer leakage",
    "permissions-policy": "Restricts powerful features",
    "cross-origin-opener-policy": "Cross-origin isolation",
    "cross-origin-embedder-policy": "Cross-origin isolation",
    "cross-origin-resource-policy": "Cross-origin resource control",
}


async def security_headers_audit(url: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10.0, verify=False, follow_redirects=True) as c:
        try:
            r = await c.get(url)
        except Exception as e:
            return {"url": url, "error": str(e)}
    h = {k.lower(): v for k, v in r.headers.items()}
    findings = []
    grade = 100
    for header, desc in SECURITY_HEADERS.items():
        if header not in h:
            findings.append({"header": header, "level": "missing", "desc": desc})
            grade -= 10
    # Specific checks
    sts = h.get("strict-transport-security", "")
    if "max-age" in sts:
        try:
            age = int(sts.split("max-age=")[1].split(";")[0])
            if age < 15768000: findings.append({"header": "strict-transport-security", "level": "weak", "desc": f"max-age too short ({age}s)"})
        except: pass
    csp = h.get("content-security-policy", "")
    if "unsafe-inline" in csp or "unsafe-eval" in csp:
        findings.append({"header": "content-security-policy", "level": "weak", "desc": "uses unsafe-* directive"})
    if h.get("x-frame-options", "").upper() not in ("DENY", "SAMEORIGIN"):
        findings.append({"header": "x-frame-options", "level": "weak", "desc": "non-standard value"})
    # Server fingerprint leakage
    leaks = [k for k in ("server", "x-powered-by", "x-aspnet-version") if k in h]
    if leaks: findings.append({"header": ",".join(leaks), "level": "info", "desc": "server fingerprint leaked"})
    return {
        "url": url, "status": r.status_code,
        "all_headers": h, "findings": findings,
        "grade": max(0, grade),
    }


async def cors_test(url: str, origin: str = "https://evil.example") -> Dict[str, Any]:
    """Probe CORS with several origins; flag wildcard + credentials anti-pattern."""
    tests = [origin, "null", "https://" + url.split("//")[-1].split("/")[0]]
    out: List[Dict] = []
    async with httpx.AsyncClient(timeout=10.0, verify=False) as c:
        for o in tests:
            try:
                r = await c.options(url, headers={"Origin": o,
                                                   "Access-Control-Request-Method": "GET"})
                acao = r.headers.get("access-control-allow-origin")
                acac = r.headers.get("access-control-allow-credentials")
                vary = r.headers.get("vary", "")
                out.append({"origin_sent": o, "ACAO": acao, "ACAC": acac, "vary": vary, "status": r.status_code})
            except Exception as e:
                out.append({"origin_sent": o, "error": str(e)})
    findings = []
    for t in out:
        if t.get("ACAO") == "*" and (t.get("ACAC") or "").lower() == "true":
            findings.append("CRITICAL: ACAO=* with ACAC=true (browsers will reject, but indicates intent)")
        if t.get("ACAO") == t.get("origin_sent") and (t.get("ACAC") or "").lower() == "true":
            findings.append(f"reflects origin {t['origin_sent']} with credentials — possible CORS misconfig")
        if t.get("ACAO") == "null" and (t.get("ACAC") or "").lower() == "true":
            findings.append("allows Origin: null with credentials — exploitable from sandboxed iframes")
    return {"url": url, "tests": out, "findings": findings}