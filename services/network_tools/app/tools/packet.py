"""Scapy-based short packet captures + retransmission analysis."""
import os
from typing import Dict, Any, List
from collections import defaultdict


def capture(iface: str = None, bpf_filter: str = "tcp", seconds: int = 5,
           max_packets: int = 200) -> Dict[str, Any]:
    """Sniff for `seconds`. Requires NET_ADMIN/NET_RAW (already in compose)."""
    seconds = min(seconds, int(os.getenv("PACKET_CAPTURE_MAX_SECONDS", "15")))
    try:
        from scapy.all import sniff
    except ImportError:
        return {"error": "scapy not available"}
    try:
        pkts = sniff(iface=iface, filter=bpf_filter, timeout=seconds, count=max_packets)
    except Exception as e:
        return {"error": str(e)}

    summary = []
    proto_count: Dict[str, int] = defaultdict(int)
    talkers: Dict[str, int] = defaultdict(int)
    for p in pkts:
        try:
            from scapy.layers.inet import IP, TCP, UDP
            if IP in p:
                src = p[IP].src; dst = p[IP].dst
                proto = "TCP" if TCP in p else "UDP" if UDP in p else "IP"
                proto_count[proto] += 1
                talkers[src] += 1
                if len(summary) < 50:
                    flags = str(p[TCP].flags) if TCP in p else ""
                    summary.append(f"{src} -> {dst} {proto} {flags} len={len(p)}")
        except Exception:
            continue
    top_talkers = sorted(talkers.items(), key=lambda x: -x[1])[:10]
    return {
        "iface": iface, "filter": bpf_filter, "seconds": seconds,
        "captured": len(pkts), "by_proto": dict(proto_count),
        "top_talkers": top_talkers, "sample": summary,
    }


def retransmission_analyze(iface: str = None, seconds: int = 10) -> Dict[str, Any]:
    """Detect TCP retransmissions by tracking duplicate seq numbers."""
    try:
        from scapy.all import sniff
        from scapy.layers.inet import IP, TCP
    except ImportError:
        return {"error": "scapy not available"}
    seconds = min(seconds, 30)
    try:
        pkts = sniff(iface=iface, filter="tcp", timeout=seconds, count=2000)
    except Exception as e:
        return {"error": str(e)}
    seen: Dict[tuple, int] = defaultdict(int)
    flows = defaultdict(int)
    for p in pkts:
        if IP in p and TCP in p:
            key = (p[IP].src, p[TCP].sport, p[IP].dst, p[TCP].dport, p[TCP].seq)
            seen[key] += 1
            flows[(p[IP].src, p[IP].dst)] += 1
    retrans = {k: v for k, v in seen.items() if v > 1}
    return {
        "total_packets": len(pkts),
        "retransmissions": len(retrans),
        "retrans_rate": round(len(retrans) / max(1, len(pkts)), 4),
        "top_flows": sorted(flows.items(), key=lambda x: -x[1])[:5],
    }