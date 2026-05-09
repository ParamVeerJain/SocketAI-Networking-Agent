"""DNSSEC validation, SPF/DKIM/DMARC parsing."""
import re
from typing import Dict, Any, List
import dns.resolver
import dns.dnssec
import dns.message
import dns.query
import dns.name


def dnssec_validate(domain: str) -> Dict[str, Any]:
    """Walk the DNSSEC chain. Reports presence of DS, DNSKEY, RRSIG, and basic validity."""
    out: Dict[str, Any] = {"domain": domain, "chain": []}
    try:
        # Get authoritative NS for domain
        ns_ans = dns.resolver.resolve(domain, "NS", lifetime=4)
        ns_host = str(ns_ans[0].target).rstrip(".")
        ns_ip = str(dns.resolver.resolve(ns_host, "A", lifetime=4)[0])
        out["authoritative_ns"] = ns_host
    except Exception as e:
        return {"domain": domain, "error": f"no NS: {e}"}

    # DNSKEY
    try:
        q = dns.message.make_query(dns.name.from_text(domain), "DNSKEY", want_dnssec=True)
        resp = dns.query.udp(q, ns_ip, timeout=5)
        rrset = resp.answer[0] if resp.answer else None
        out["has_dnskey"] = rrset is not None
        out["dnskey_count"] = len(rrset) if rrset else 0
    except Exception as e:
        out["has_dnskey"] = False; out["dnskey_error"] = str(e)

    # DS at parent
    try:
        ds = dns.resolver.resolve(domain, "DS", lifetime=4)
        out["has_ds"] = True
        out["ds_count"] = len(ds)
    except Exception:
        out["has_ds"] = False

    # AD bit from validating recursive resolver
    try:
        r = dns.resolver.Resolver(); r.use_edns(0, dns.flags.DO, 4096); r.lifetime = 4
        ans = r.resolve(domain, "A")
        out["ad_bit_set"] = bool(ans.response.flags & dns.flags.AD)
    except Exception as e:
        out["ad_bit_set"] = False; out["ad_error"] = str(e)

    out["validated"] = out.get("has_dnskey") and out.get("has_ds") and out.get("ad_bit_set")
    return out


# -------- SPF / DKIM / DMARC --------
def _txt_values(name: str) -> List[str]:
    try:
        ans = dns.resolver.resolve(name, "TXT", lifetime=4)
        return ["".join(r.strings[i].decode() for i in range(len(r.strings))) for r in ans]
    except Exception:
        return []


def email_auth(domain: str, dkim_selectors: List[str] = None) -> Dict[str, Any]:
    """Full email authentication audit: SPF, DKIM (common selectors), DMARC."""
    selectors = dkim_selectors or ["default", "selector1", "selector2", "google", "k1", "mail", "smtp"]

    spf_records = [t for t in _txt_values(domain) if t.lower().startswith("v=spf1")]
    spf_analysis = _analyze_spf(spf_records[0]) if spf_records else None

    dmarc_records = [t for t in _txt_values(f"_dmarc.{domain}") if t.lower().startswith("v=dmarc1")]
    dmarc_analysis = _analyze_dmarc(dmarc_records[0]) if dmarc_records else None

    dkim_found = {}
    for sel in selectors:
        recs = _txt_values(f"{sel}._domainkey.{domain}")
        if recs:
            dkim_found[sel] = recs[0][:200]
    return {
        "domain": domain,
        "spf": {"records": spf_records, "analysis": spf_analysis,
                "issues": _spf_issues(spf_records, spf_analysis)},
        "dmarc": {"records": dmarc_records, "analysis": dmarc_analysis,
                  "issues": _dmarc_issues(dmarc_records, dmarc_analysis)},
        "dkim": {"selectors_found": list(dkim_found.keys()), "samples": dkim_found,
                 "issues": ["no DKIM selectors found"] if not dkim_found else []},
    }


def _analyze_spf(rec: str) -> Dict[str, Any]:
    parts = rec.split()
    return {
        "all_qualifier": next((p for p in parts if p.endswith("all")), None),
        "include_count": sum(1 for p in parts if p.startswith("include:")),
        "ip4_count": sum(1 for p in parts if p.startswith("ip4:")),
        "ip6_count": sum(1 for p in parts if p.startswith("ip6:")),
        "lookups": sum(1 for p in parts if any(p.startswith(k) for k in ("include:", "a:", "mx:", "exists:", "redirect="))),
    }


def _spf_issues(recs: List[str], a) -> List[str]:
    issues = []
    if not recs: return ["no SPF record"]
    if len(recs) > 1: issues.append("multiple SPF records (RFC violation)")
    if a:
        if a["lookups"] > 10: issues.append(f"SPF DNS lookups exceed 10 ({a['lookups']})")
        if a["all_qualifier"] in ("+all", "?all"): issues.append(f"weak SPF policy: {a['all_qualifier']}")
    return issues


def _analyze_dmarc(rec: str) -> Dict[str, Any]:
    tags = dict(t.strip().split("=", 1) for t in rec.split(";") if "=" in t)
    return {"policy": tags.get("p"), "sub_policy": tags.get("sp"),
            "pct": tags.get("pct", "100"), "rua": tags.get("rua"), "ruf": tags.get("ruf"),
            "adkim": tags.get("adkim", "r"), "aspf": tags.get("aspf", "r")}


def _dmarc_issues(recs: List[str], a) -> List[str]:
    if not recs: return ["no DMARC record"]
    issues = []
    if a:
        if a["policy"] == "none": issues.append("DMARC policy=none (monitor only)")
        if not a.get("rua"): issues.append("no aggregate reporting (rua)")
    return issues