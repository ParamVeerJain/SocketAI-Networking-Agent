"""No-tools chat agent (cheap model)."""
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from app.llm import supervisor_llm
from app.graph.state import SocketAIState

GC_SYS = """You are SocketAI, a personal networking & security assistant.
You are speaking with {user}. Be concise, technical when needed, friendly otherwise.
Use the user facts and prior context if relevant. Do not invent tool output."""


async def general_chat_node(state: SocketAIState) -> dict:
    llm = supervisor_llm(temperature=0.4)
    sys = GC_SYS.format(user=state.get("user_id", "veer"))
    blocks = [SystemMessage(content=sys)]
    if state.get("summary"):
        blocks.append(SystemMessage(content=f"Earlier in this conversation: {state['summary']}"))
    if state.get("semantic_context"):
        blocks.append(SystemMessage(content=f"Known facts:\n{state['semantic_context']}"))
    if state.get("episodic_context"):
        blocks.append(SystemMessage(content=f"Possibly relevant past chats:\n{state['episodic_context']}"))
    blocks.extend(state.get("messages", []))
    blocks.append(HumanMessage(content=state["user_input"]))

    resp = await llm.ainvoke(blocks)
    usage = getattr(resp, "usage_metadata", {}) or {}
    return {
        "final_answer": resp.content,
        "messages": [HumanMessage(content=state["user_input"]), AIMessage(content=resp.content)],
        "usage": {"input_tokens": usage.get("input_tokens", 0),
                  "output_tokens": usage.get("output_tokens", 0)},
        "tool_calls": [],
    }