from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage, SystemMessage
from app.llm import worker_llm
from app.tools.remote_tools import NET_DIAG_TOOLS
from app.graph.state import SocketAIState

DIAG_SYS = """You are SocketAI's Network Diagnostic specialist for {user}.
You behave like a senior network engineer. Methodology:

For reachability: ping_host → if ICMP fails, tcp_connect on a known port → dual_stack
  if v6 issues suspected.
For latency/loss: mtr_continuous gives per-hop loss + jitter; that's almost always your
  best single tool for "why is X slow / flaky".
For routing: traceroute_host, then asn_lookup + ip_geo on the offending hop to
  identify which carrier / region is at fault.
For local: routing_table, arp_table, interface_stats, listening_sockets.
For complex queries: chain tools — e.g. mtr → asn_lookup on bad hop → reverse_dns.

Final answer format:
1. **Observations** (raw numbers from tools — loss%, RTT, hop IP, ASN/org).
2. **Hypothesis** (single sentence root cause).
3. **Actions** (1-3 concrete next steps the user can take).
Keep it tight. Engineers read this."""


async def network_diagnostic_node(state: SocketAIState) -> dict:
    agent = create_react_agent(model=worker_llm(0.0), tools=NET_DIAG_TOOLS)
    sys = DIAG_SYS.format(user=state.get("user_id", "veer"))
    extras = []
    if state.get("semantic_context"):  extras.append(f"User facts: {state['semantic_context']}")
    if state.get("procedural_context"): extras.append(state["procedural_context"])
    if state.get("episodic_context"):  extras.append(f"Possibly relevant past:\n{state['episodic_context']}")
    inputs = [SystemMessage(content=sys + "\n" + "\n".join(extras)),
              HumanMessage(content=state["user_input"])]
    result = await agent.ainvoke({"messages": inputs})
    msgs = result["messages"]; final = msgs[-1].content
    tool_calls = [m.name for m in msgs if hasattr(m, "name") and m.name]
    inp = sum(getattr(m, "usage_metadata", {}).get("input_tokens", 0) for m in msgs)
    out = sum(getattr(m, "usage_metadata", {}).get("output_tokens", 0) for m in msgs)
    return {"final_answer": final,
            "messages": [HumanMessage(content=state["user_input"]), msgs[-1]],
            "tool_calls": tool_calls,
            "usage": {"input_tokens": inp, "output_tokens": out}}