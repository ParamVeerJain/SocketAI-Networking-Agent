from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage, SystemMessage
from app.llm import worker_llm
from app.tools.remote_tools import PERFORMANCE_TOOLS
from app.graph.state import SocketAIState

PERF_SYS = """You are SocketAI's Performance specialist.
For "X is slow" complaints, your reflex order:
1. http_timing_breakdown → which phase (DNS / TCP / TLS / TTFB) dominates.
2. ping_host or mtr_continuous → reachability + path stability.
3. jitter_measure if RTT looks unstable.
4. bandwidth_estimate against a known endpoint to confirm pipe.
5. packet_capture / retrans_analyze if the wire might be lossy.
6. bandwidth_forecast when given historical samples.
Final answer: phase-by-phase numbers, the bottleneck identified, evidence, and a fix plan."""


async def performance_node(state: SocketAIState) -> dict:
    agent = create_react_agent(model=worker_llm(0.0), tools=PERFORMANCE_TOOLS)
    result = await agent.ainvoke({"messages": [
        SystemMessage(content=PERF_SYS),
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