from langchain_core.messages import SystemMessage

from app.graph.prompt import MEDICAL_AGENT_PROMPT
from app.graph.state import AgentState
from app.graph.tools.rag import search_knowledge_base
from app.services.llm_service import get_llm_service

TOOLS = [search_knowledge_base]
_llm_with_tools = None


def _get_llm_with_tools():
    global _llm_with_tools

    if _llm_with_tools is None:
        _llm_with_tools = get_llm_service().llm.bind_tools(TOOLS)  # type: ignore

    return _llm_with_tools


async def agent_node(state: AgentState):
    sys_msg = SystemMessage(content=MEDICAL_AGENT_PROMPT)
    messages = [sys_msg] + state["messages"]
    response = await _get_llm_with_tools().ainvoke(messages)
    return {"messages": [response]}
