"""JWT inspection: decode, weakness checks, common pitfalls."""
import base64
import json
from typing import Dict, Any
import jwt as pyjwt


def _b64_pad(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def jwt_inspect(token: str) -> Dict[str, Any]:
    """Decode without verification + weakness checks. Never trust unverified claims."""
    parts = token.split(".")
    if len(parts) != 3: return {"error": "not a JWT (need 3 parts)"}
    try:
        header = json.loads(_b64_pad(parts[0]))
        payload = json.loads(_b64_pad(parts[1]))
    except Exception as e:
        return {"error": f"decode failed: {e}"}

    findings = []
    alg = header.get("alg", "")
    if alg.lower() == "none": findings.append("CRITICAL: alg=none — signature bypass possible")
    if alg.upper() == "HS256":
        findings.append("HS256: try common-secret bruteforce (e.g. 'secret', 'password')")
    if alg.upper().startswith("RS") and "kid" in header:
        findings.append(f"kid header present: {header['kid']} — check for kid-injection / SQLi")
    if "x5u" in header or "jku" in header:
        findings.append(f"{'x5u' if 'x5u' in header else 'jku'} present — verify origin restriction")

    # Expiry checks (purely informational since no validation here)
    import time
    now = int(time.time())
    if "exp" in payload:
        if payload["exp"] < now: findings.append(f"token expired ({now - payload['exp']}s ago)")
        elif payload["exp"] - now > 86400 * 30: findings.append("very long expiry (>30 days)")
    if "iat" in payload and payload["iat"] > now + 60: findings.append("iat in future — clock skew or forgery")
    if "sub" not in payload: findings.append("no 'sub' claim")
    if "iss" not in payload: findings.append("no 'iss' claim")

    return {"header": header, "payload": payload, "alg": alg,
            "findings": findings, "raw_signature_present": bool(parts[2])}


def jwt_brute_hs256(token: str, wordlist: list[str]) -> Dict[str, Any]:
    """Try a small wordlist of HS256 secrets. Returns secret if found."""
    parts = token.split(".")
    if len(parts) != 3: return {"error": "not a JWT"}
    try:
        header = json.loads(_b64_pad(parts[0]))
    except Exception as e:
        return {"error": str(e)}
    if header.get("alg", "").upper() != "HS256":
        return {"error": "only HS256 supported"}
    for secret in wordlist:
        try:
            pyjwt.decode(token, secret, algorithms=["HS256"])
            return {"cracked": True, "secret": secret}
        except pyjwt.InvalidSignatureError:
            continue
        except Exception:
            continue
    return {"cracked": False, "tried": len(wordlist)}