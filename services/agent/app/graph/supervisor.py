"""Cheap-model supervisor — routes to one of 7 workers.
Uses JSON mode (more reliable on small models than function-calling) with a
defensive parser + fallback to general_chat if anything goes sideways.
"""
import json
import re
from typing import Literal
from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage, HumanMessage
from app.llm import supervisor_llm
from app.graph.state import SocketAIState

AGENTS = ["general_chat", "network_diagnostic", "dns_tls", "recon",
          "api_security", "performance", "command_executor"]


class RouteDecision(BaseModel):
    next: Literal["general_chat", "network_diagnostic", "dns_tls", "recon",
                  "api_security", "performance", "command_executor"] = Field(
        description="Which specialist agent should handle this turn.")
    reason: str = Field(description="One-sentence justification.")

SUPERVISOR_SYS = """You are SocketAI's router. Pick exactly ONE specialist agent.

AGENTS:
- general_chat: greetings, conceptual questions, explanations, NO real targets.
- network_diagnostic: connectivity, latency, routing, MTU, ASN/Geo, listening
  sockets, processes, system health, routing/ARP table, interface stats, WiFi.
- dns_tls: DNS records, propagation, DNSSEC, SPF/DKIM/DMARC, TLS handshake,
  cert chain, weak ciphers, Certificate Transparency.
- recon: port scanning, banner grabbing, subdomain enumeration, tech-stack
  fingerprinting, WAF detection.
- api_security: HTTP/REST/GraphQL, ad-hoc requests (GET/POST/etc.), endpoint
  fuzzing, security headers, CORS, JWT, rate-limit testing.
- performance: TCP/TLS/TTFB timing breakdown, throughput, jitter, bandwidth
  forecasting, packet capture, retransmission analysis.
- command_executor: explicit "run X" / "execute X" requests for whitelisted
  shell binaries (nslookup, dig, netstat, curl, openssl, etc.).

EXAMPLES (memorize these patterns):
- "hi" → general_chat
- "what is DNSSEC" → general_chat
- "ping 1.1.1.1" → network_diagnostic
- "trace to github.com" → network_diagnostic
- "what's listening" → network_diagnostic
- "show processes" → network_diagnostic
- "show routing table" → network_diagnostic
- "ASN of 8.8.8.8" → network_diagnostic
- "DNS records for github.com" → dns_tls
- "is DNSSEC valid for x" → dns_tls
- "TLS cert of x" → dns_tls
- "scan ports on x" → recon
- "subdomains of x" → recon
- "fingerprint stack of x" → recon
- "GET https://x.com/api" → api_security
- "POST to x" → api_security
- "test endpoint x" → api_security
- "security headers of x" → api_security
- "inspect this jwt" → api_security
- "why is x slow" → performance
- "timing breakdown for x" → performance
- "measure jitter to x" → performance
- "run netstat" → command_executor
- "execute dig +short x" → command_executor

OUTPUT: ONLY strict JSON, no prose, no fences, no <function=...> wrappers:
{"next": "<agent_name>", "reason": "<one short sentence>"}"""
# SUPERVISOR_SYS = """You are SocketAI's router. Pick exactly ONE specialist:

# - general_chat: greetings, conceptual questions, explanations, anything that
#   doesn't need to query a real network target or local system.
# - network_diagnostic: connectivity / latency / packet loss / routing / MTU /
#   dual-stack / ASN / GeoIP / "why is X slow" / local interfaces / listening
#   sockets / processes / system health / running whitelisted commands.
# - dns_tls: DNS records / propagation / DNSSEC / SPF/DKIM/DMARC / TLS handshake /
#   cert chain / cert expiry / weak ciphers / CT log searches.
# - recon: port scanning / banner grabbing / subdomain enumeration / tech-stack
#   fingerprinting / WAF detection.
# - api_security: HTTP/REST/GraphQL probing / endpoint fuzzing / security headers /
#   CORS / JWT / rate-limit testing / Postman-style requests.
# - performance: download throughput / DNS+TCP+TLS+TTFB timing breakdown / jitter /
#   bandwidth forecasting / packet capture / retransmission analysis.
# - command_executor: ONLY when the user explicitly says "run X" / "execute X"
#   AND no other agent is a better fit.

# Rules:
# 1. Prefer general_chat when the user is NOT pointing at a concrete target.
# 2. "what's listening" / "show processes" / "show routing table" → network_diagnostic.
# 3. If the request is run-a-shell-command-shaped → command_executor.

# Respond with STRICT JSON ONLY: {"next": "...", "reason": "..."}.
# No prose, no code fences, no <function=...> wrapper."""


def _parse_decision(text: str) -> tuple[str, str]:
    """Robust extraction. Tolerates fences, stray tags, leading prose."""
    text = text.strip()
    # Strip code fences
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    # Strip <function=...> wrappers if the model leaks them
    text = re.sub(r"^<function=\w+>\s*", "", text)
    text = re.sub(r"\s*</function>\s*$", "", text)
    # Try direct parse first
    try:
        data = json.loads(text)
    except Exception:
        # Find the first balanced object containing "next"
        m = re.search(r'\{[^{}]*"next"[^{}]*\}', text, re.DOTALL)
        if not m:
            return "general_chat", "supervisor produced no JSON; defaulting"
        try: data = json.loads(m.group(0))
        except Exception: return "general_chat", "supervisor JSON unparseable"
    nxt = data.get("next", "general_chat")
    if nxt not in AGENTS: nxt = "general_chat"
    return nxt, str(data.get("reason", ""))[:200]


async def supervisor_node(state: SocketAIState) -> dict:
    llm = supervisor_llm()           # plain ChatGroq, no structured output binding
    sem = state.get("semantic_context", "")
    proc = state.get("procedural_context", "")
    extra = ""
    if sem: extra += f"\n\nUser facts:\n{sem}"
    if proc: extra += f"\n\n{proc}"

    try:
        # Force Groq's JSON mode — server-side guarantees valid JSON output
        resp = await llm.ainvoke(
            [SystemMessage(content=SUPERVISOR_SYS + extra),
             HumanMessage(content=state["user_input"])],
            response_format={"type": "json_object"},
        )
        next_agent, reason = _parse_decision(resp.content)
    except Exception as e:
        next_agent, reason = "general_chat", f"supervisor failed: {type(e).__name__}"
    return {"next_agent": next_agent, "route_reason": reason}
# """Cheap-model supervisor — routes to one of 7 workers."""
# from typing import Literal
# from pydantic import BaseModel, Field
# from langchain_core.messages import SystemMessage, HumanMessage
# from app.llm import supervisor_llm
# from app.graph.state import SocketAIState

# AGENTS = ["general_chat", "network_diagnostic", "dns_tls", "recon",
#           "api_security", "performance", "command_executor"]


# class RouteDecision(BaseModel):
#     next: Literal["general_chat", "network_diagnostic", "dns_tls", "recon",
#                   "api_security", "performance", "command_executor"] = Field(
#         description="Which specialist agent should handle this turn.")
#     reason: str = Field(description="One-sentence justification.")


# SUPERVISOR_SYS = """You are SocketAI's router. Pick exactly ONE specialist:

# - general_chat: greetings, conceptual questions, explanations, planning conversation;
#   anything that doesn't need to query a real network target or local system.
# - network_diagnostic: connectivity / latency / packet loss / routing / MTU / dual-stack /
#   ASN / GeoIP / "why is X slow" investigations / local interface or routing inspection.
# - dns_tls: DNS records / propagation / DNSSEC / SPF/DKIM/DMARC / TLS handshake /
#   cert chain / cert expiry / weak ciphers / CT log searches.
# - recon: port scanning / banner grabbing / subdomain enumeration / tech-stack
#   fingerprinting / WAF detection / discovering services on a target.
# - api_security: HTTP/REST/GraphQL probing / endpoint fuzzing / security headers /
#   CORS misconfig / JWT inspection or cracking / rate-limit testing / Postman-style requests.
# - performance: download throughput / TCP+TLS+TTFB timing breakdown / jitter / bandwidth
#   trend forecasting / packet capture / retransmission analysis.
# - command_executor: explicit user requests to run whitelisted system commands
#   (ip/route/netstat/curl/dig/iptables/etc.) when no other agent fits.

# Rules:
# 1. Prefer general_chat when the user is NOT pointing at a concrete target (host/URL/IP/domain).
# 2. If a query mixes diagnosis and DNS/TLS, prefer the more specific one (dns_tls > network_diagnostic).
# 3. If the user says "test my API" / mentions endpoints/auth/headers/JWT → api_security.
# 4. Output STRICT JSON: {"next": "...", "reason": "..."}. No prose, no fences."""


# async def supervisor_node(state: SocketAIState) -> dict:
#     llm = supervisor_llm().with_structured_output(RouteDecision)
#     sem = state.get("semantic_context", "")
#     proc = state.get("procedural_context", "")
#     extra = ""
#     if sem: extra += f"\nUser facts:\n{sem}"
#     if proc: extra += f"\n{proc}"
#     decision: RouteDecision = await llm.ainvoke([
#         SystemMessage(content=SUPERVISOR_SYS + extra),
#         HumanMessage(content=state["user_input"]),
#     ])
#     return {"next_agent": decision.next, "route_reason": decision.reason}