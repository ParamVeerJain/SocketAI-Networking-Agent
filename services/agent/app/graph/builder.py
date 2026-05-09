"""Assemble the full graph: prepare → supervisor → worker → finalize."""
from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage, AIMessage
from app.graph.state import SocketAIState
from app.graph.supervisor import supervisor_node
from app.graph.agents.general_chat import general_chat_node
from app.graph.agents.network_diagnostic import network_diagnostic_node
from app.graph.agents.dns_tls import dns_tls_node
from app.graph.agents.recon import recon_node
from app.graph.agents.api_security import api_security_node
from app.graph.agents.performance import performance_node
from app.graph.agents.command_executor import command_executor_node
from app.memory.manager import memory, chats
from app.memory.working import maybe_summarize
from app.config import settings


async def prepare_node(state: SocketAIState) -> dict:
    user_id = state["user_id"]; sid = state["session_id"]
    sem = await memory.get_semantic(user_id)
    proc = await memory.get_procedural()
    epi = await memory.recall_episodic(user_id, state["user_input"], exclude_session=sid)
    epi_text = "\n".join(f"- ({r['role']}) {r['text'][:200]}" for r in epi) if epi else ""
    raw = await chats.get_recent(sid, limit=settings.WORKING_WINDOW * 2)
    history_dicts = [{"role": m["role"], "content": m["content"]} for m in raw]
    summary, kept = await maybe_summarize(history_dicts)
    kept_msgs = []
    for m in kept:
        kept_msgs.append(HumanMessage(content=m["content"]) if m["role"] == "user"
                          else AIMessage(content=m["content"]))
    return {"semantic_context": sem, "procedural_context": proc,
            "episodic_context": epi_text, "summary": summary, "messages": kept_msgs}


async def finalize_node(state: SocketAIState) -> dict:
    sid = state["session_id"]; user_id = state["user_id"]
    user_input = state["user_input"]; answer = state.get("final_answer", "")
    await chats.save(sid, user_id, "user", user_input)
    await chats.save(sid, user_id, "assistant", answer,
                     metadata={"route": state.get("next_agent"),
                              "tools": state.get("tool_calls", [])})
    await memory.add_episode(user_id, sid, user_input, "user")
    await memory.add_episode(user_id, sid, answer, "assistant")
    await memory.extract_semantic(user_id, sid, user_input)
    return {"final_answer": answer} 


def route_after_supervisor(state: SocketAIState) -> str:
    return state.get("next_agent", "general_chat")


def build_graph():
    g = StateGraph(SocketAIState)
    g.add_node("prepare", prepare_node)
    g.add_node("supervisor", supervisor_node)
    g.add_node("general_chat", general_chat_node)
    g.add_node("network_diagnostic", network_diagnostic_node)
    g.add_node("dns_tls", dns_tls_node)
    g.add_node("recon", recon_node)
    g.add_node("api_security", api_security_node)
    g.add_node("performance", performance_node)
    g.add_node("command_executor", command_executor_node)
    g.add_node("finalize", finalize_node)

    g.add_edge(START, "prepare")
    g.add_edge("prepare", "supervisor")
    g.add_conditional_edges("supervisor", route_after_supervisor, {
        "general_chat": "general_chat",
        "network_diagnostic": "network_diagnostic",
        "dns_tls": "dns_tls",
        "recon": "recon",
        "api_security": "api_security",
        "performance": "performance",
        "command_executor": "command_executor",
    })
    for w in ["general_chat", "network_diagnostic", "dns_tls", "recon",
              "api_security", "performance", "command_executor"]:
        g.add_edge(w, "finalize")
    g.add_edge("finalize", END)
    return g.compile()


GRAPH = build_graph()