from langchain_core.messages import SystemMessage

from app.graph.prompt import PATIENT_WORKER_PROMPT
from app.graph.state import AgentState
from app.graph.tools.patients import lookup_patient_history
from app.services.llm_service import get_llm_service

tools = [lookup_patient_history]
SYSTEM_PROMPT = PATIENT_WORKER_PROMPT
_llm_with_tools = None


def _get_llm_with_tools():
    global _llm_with_tools

    if _llm_with_tools is None:
        _llm_with_tools = get_llm_service().llm.bind_tools(tools)  # type: ignore

    return _llm_with_tools


async def patient_worker_node(state: AgentState):
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
    response = await _get_llm_with_tools().ainvoke(messages)
    return {"messages": [response]}
