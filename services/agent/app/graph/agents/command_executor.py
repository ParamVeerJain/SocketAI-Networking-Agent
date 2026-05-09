from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage, SystemMessage
from app.llm import worker_llm
from app.tools.remote_tools import COMMAND_TOOLS
from app.graph.state import SocketAIState

CMD_SYS = """You execute whitelisted system commands. Translate the user's
intent into the right argv list. Available binaries: ping, traceroute, mtr,
nslookup, dig, ip, ifconfig, ipconfig, netstat, ss, arp, nmap, curl, host, route.
If the user asks for something requiring an unallowed binary, decline and suggest alternatives."""


async def command_executor_node(state: SocketAIState) -> dict:
    agent = create_react_agent(model=worker_llm(0.0), tools=COMMAND_TOOLS)
    inputs = [SystemMessage(content=CMD_SYS),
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