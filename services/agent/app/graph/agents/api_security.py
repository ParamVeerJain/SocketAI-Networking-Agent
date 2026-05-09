from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage, SystemMessage
from app.llm import worker_llm
from app.tools.remote_tools import API_SECURITY_TOOLS
from app.graph.state import SocketAIState

API_SEC_SYS = """You are SocketAI's API/HTTP Security specialist.
Methodology:
1. fingerprint_stack on the base URL for stack awareness.
2. security_headers_audit to grade hardening.
3. http_fuzz when discovering endpoints.
4. cors_test if browser/cookie auth is in scope.
5. jwt_inspect when a Bearer token is provided.
6. rate_limit_probe ONLY if the user explicitly authorizes load.
For ad-hoc Postman-style needs: http_request directly.
Final answer: status codes, anomalies, security posture grade, exploitability rating, and fix actions.
Be terse. Cite tool output."""


async def api_security_node(state: SocketAIState) -> dict:
    agent = create_react_agent(model=worker_llm(0.0), tools=API_SECURITY_TOOLS)
    result = await agent.ainvoke({"messages": [
        SystemMessage(content=API_SEC_SYS),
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