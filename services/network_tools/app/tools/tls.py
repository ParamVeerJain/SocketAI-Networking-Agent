"""Deep TLS/certificate inspection."""
import socket
import ssl
import datetime
from typing import Dict, Any, List
from cryptography import x509
from cryptography.hazmat.backends import default_backend
import httpx


WEAK_CIPHERS = {"RC4", "DES", "3DES", "MD5", "EXPORT", "NULL", "anon"}
DEPRECATED_PROTOS = {"SSLv2", "SSLv3", "TLSv1", "TLSv1.1"}


def tls_inspect(host: str, port: int = 443) -> Dict[str, Any]:
    """Full TLS handshake inspection: cert chain, SAN, expiry, signature alg."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((host, port), timeout=8) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                der = ssock.getpeercert(binary_form=True)
                cipher = ssock.cipher()
                version = ssock.version()
                # Get peer cert chain via SSL_get_verify_result side: only leaf via getpeercert here.
                # For full chain, use OpenSSL command (fallback).
        cert = x509.load_der_x509_certificate(der, default_backend())
        san: List[str] = []
        try:
            ext = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName)
            san = [n.value for n in ext.value]
        except x509.ExtensionNotFound:
            pass
        now = datetime.datetime.utcnow()
        days_left = (cert.not_valid_after - now).days
        return {
            "host": host, "port": port,
            "tls_version": version,
            "cipher": {"name": cipher[0], "version": cipher[1], "bits": cipher[2]} if cipher else None,
            "subject": cert.subject.rfc4514_string(),
            "issuer": cert.issuer.rfc4514_string(),
            "san": san,
            "not_before": cert.not_valid_before.isoformat(),
            "not_after": cert.not_valid_after.isoformat(),
            "days_until_expiry": days_left,
            "expired": days_left < 0,
            "expiring_soon": 0 <= days_left <= 30,
            "signature_algorithm": cert.signature_algorithm_oid._name,
            "serial": format(cert.serial_number, "x"),
            "weak_signature": "sha1" in cert.signature_algorithm_oid._name.lower() or "md5" in cert.signature_algorithm_oid._name.lower(),
        }
    except Exception as e:
        return {"host": host, "port": port, "error": str(e)}


def tls_vuln_check(host: str, port: int = 443) -> Dict[str, Any]:
    """Probe each TLS/SSL version individually; flag deprecated support."""
    versions = {
        "SSLv3": ssl.TLSVersion.SSLv3 if hasattr(ssl.TLSVersion, "SSLv3") else None,
        "TLSv1": ssl.TLSVersion.TLSv1,
        "TLSv1.1": ssl.TLSVersion.TLSv1_1,
        "TLSv1.2": ssl.TLSVersion.TLSv1_2,
        "TLSv1.3": ssl.TLSVersion.TLSv1_3,
    }
    supported: Dict[str, Any] = {}
    for name, ver in versions.items():
        if ver is None: continue
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        try:
            ctx.minimum_version = ver; ctx.maximum_version = ver
        except Exception:
            supported[name] = "unsupported_locally"; continue
        try:
            with socket.create_connection((host, port), timeout=4) as s:
                with ctx.wrap_socket(s, server_hostname=host) as ss:
                    supported[name] = ss.cipher()[0]
        except Exception as e:
            supported[name] = f"refused/{type(e).__name__}"
    findings = []
    for proto in DEPRECATED_PROTOS:
        if isinstance(supported.get(proto), str) and not supported[proto].startswith("refused"):
            findings.append(f"server accepts deprecated {proto}")
    cipher = supported.get("TLSv1.2") or supported.get("TLSv1.3") or ""
    if isinstance(cipher, str):
        for w in WEAK_CIPHERS:
            if w.lower() in cipher.lower():
                findings.append(f"weak cipher seen: {cipher}")
    return {"host": host, "port": port, "by_version": supported, "findings": findings}


async def ct_log_search(domain: str, limit: int = 50) -> Dict[str, Any]:
    """Look up issued certificates for a domain in crt.sh (Certificate Transparency)."""
    url = f"https://crt.sh/?q=%25.{domain}&output=json"
    async with httpx.AsyncClient(timeout=15.0) as c:
        try:
            r = await c.get(url)
            data = r.json()
        except Exception as e:
            return {"domain": domain, "error": str(e)}
    seen = set()
    out = []
    for row in data:
        for name in row.get("name_value", "").split("\n"):
            name = name.strip().lower()
            if name and name not in seen:
                seen.add(name); out.append(name)
                if len(out) >= limit: break
        if len(out) >= limit: break
    return {"domain": domain, "discovered_names": out, "issuers_seen": len({r.get("issuer_name") for r in data})}