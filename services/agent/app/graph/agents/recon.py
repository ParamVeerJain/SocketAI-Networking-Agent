from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage, SystemMessage
from app.llm import worker_llm
from app.tools.remote_tools import RECON_TOOLS
from app.graph.state import SocketAIState

RECON_SYS = """You are SocketAI's Reconnaissance specialist. AUTHORIZED TARGETS ONLY.
Standard sweep methodology:
1. dns_audit + ct_log_search + subdomain_enum → attack surface inventory.
2. asn_lookup on resolved IPs to confirm ownership boundary.
3. quick_port_sweep (cheap) → port_scan if depth needed.
4. banner_grab on each open port.
5. fingerprint_stack + waf_detect on web ports (80/443/8080/8443).
Final answer: surface map (subdomains, IPs, ASN owner), open ports w/ services & versions,
detected stacks/WAFs, top 3 risks. Always remind that scanning unauthorized targets may be illegal."""


async def recon_node(state: SocketAIState) -> dict:
    agent = create_react_agent(model=worker_llm(0.0), tools=RECON_TOOLS)
    result = await agent.ainvoke({"messages": [
        SystemMessage(content=RECON_SYS),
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