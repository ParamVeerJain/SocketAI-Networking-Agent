from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage, SystemMessage
from app.llm import worker_llm
from app.tools.remote_tools import DNS_TLS_TOOLS
from app.graph.state import SocketAIState

DNS_TLS_SYS = """You are SocketAI's DNS & TLS specialist.
Investigate DNS records, propagation, DNSSEC, email authentication, and TLS/cert posture.
Methodology:
- For DNS issues: dns_audit first, then dns_propagation if cross-resolver inconsistency suspected;
  dnssec_validate when integrity matters; email_auth for mail deliverability.
- For TLS: tls_inspect for handshake + cert; tls_vuln_check for protocol/cipher hygiene;
  ct_log_search to find sister certs / shadow IT.
Final answer format:
1. Observations (concrete record values, days-to-expiry, AD bit, SPF lookups).
2. Root cause / risk (one paragraph).
3. Concrete remediation steps (1-3 bullets)."""


async def dns_tls_node(state: SocketAIState) -> dict:
    agent = create_react_agent(model=worker_llm(0.0), tools=DNS_TLS_TOOLS)
    result = await agent.ainvoke({"messages": [
        SystemMessage(content=DNS_TLS_SYS),
        HumanMessage(content=state["user_input"]),
    ]})
    msgs = result["messages"]; final = msgs[-1].content
    tool_calls = [m.name for m in msgs if hasattr(m, "name") and m.name]
    inp = sum(getattr(m, "usage_metadata", {}).get("input_tokens", 0) for m in msgs)
    out = sum(getattr(m, "usage_metadata", {}).get("output_tokens", 0) for m in msgs)
    return {"final_answer": final,
            "messages": [HumanMessage(content=state["user_input"]), msgs[-1]],
            "tool_calls": tool_calls,
            "usage": {"input_tokens": inp, "output_tokens": out}}