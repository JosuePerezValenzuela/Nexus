from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from langchain_core.messages import BaseMessage, SystemMessage
from langgraph.graph import END, START, StateGraph  # type: ignore
from langgraph.prebuilt import create_react_agent  # type: ignore

from app.core.session import get_session_factory
from app.graph.nodes.data_agent import build_data_agent_node
from app.graph.nodes.safety_gate import safety_gate_node
from app.graph.nodes.specialist import specialist_node
from app.graph.nodes.supervisor import supervisor_node
from app.graph.prompt import MEDICAL_AGENT_PROMPT
from app.graph.state import AgentState, merge_trace
from app.graph.tools.rag import search_knowledge_base
from app.services.llm_service import get_llm_service
from app.services.patient_service import get_patient_service

# El workflow mantiene un agente ReAct solo para literatura.
# DATA_AGENT usa un nodo directo con extraccion estructurada + service.

@dataclass(frozen=True)
class WorkflowDeps:
    llm_service_getter: Callable[[], Any]
    search_knowledge_tool: Any
    patient_service_getter: Callable[[], Any]
    session_factory_getter: Callable[[], Any]

def route_supervisor(
    state: AgentState,
) -> Literal["DOCS_AGENT", "DATA_AGENT", "FINISH"]:
    """Normaliza la salida del supervisor antes del salto condicional."""
    next_node = state.get("next")

    # Si el supervisor falla o decide terminar, el flujo continua al specialist.
    if next_node == "FINISH" or not next_node:
        return "FINISH"

    return next_node  # type: ignore


def build_workflow(deps: WorkflowDeps) -> Any:
    docs_agent: Any = None

    def get_docs_agent() -> Any:
        nonlocal docs_agent
        if docs_agent is None:
            docs_agent = create_react_agent(  # type: ignore
                model=deps.llm_service_getter().llm,
                tools=[deps.search_knowledge_tool],
            )
        return docs_agent

    async def call_docs_agent(state: AgentState) -> dict[str, Any]:
        sys_msg = SystemMessage(content=MEDICAL_AGENT_PROMPT)
        inputs = {"messages": [sys_msg] + state["messages"]}
        result = await get_docs_agent().ainvoke(inputs)  # type: ignore
        last_message: BaseMessage = result["messages"][-1]
        return {
            "messages": [last_message],
            "trace": merge_trace(
                state,
                workflow_entry={
                    "node": "DOCS_AGENT",
                    "decision": "invoke",
                    "reason": "medical_research",
                },
            ),
        }

    call_data_agent = build_data_agent_node(
        llm_service_getter=deps.llm_service_getter,
        patient_service_getter=deps.patient_service_getter,
        session_factory_getter=deps.session_factory_getter,
    )

    workflow = StateGraph(AgentState)
    workflow.add_node("supervisor", supervisor_node)  # type: ignore
    workflow.add_node("DOCS_AGENT", call_docs_agent)  # type: ignore
    workflow.add_node("DATA_AGENT", call_data_agent)  # type: ignore
    workflow.add_node("specialist", specialist_node)  # type: ignore
    workflow.add_node("safety_gate", safety_gate_node)  # type: ignore

    workflow.add_edge(START, "supervisor")
    workflow.add_conditional_edges(
        "supervisor",
        route_supervisor,
        {
            "DOCS_AGENT": "DOCS_AGENT",
            "DATA_AGENT": "DATA_AGENT",
            "FINISH": "specialist",
        },
    )
    workflow.add_edge("DOCS_AGENT", "supervisor")
    workflow.add_edge("DATA_AGENT", "supervisor")
    workflow.add_edge("specialist", "safety_gate")
    workflow.add_edge("safety_gate", END)

    return workflow.compile()  # type: ignore


_graph_cache: Any = None


def get_graph() -> Any:
    global _graph_cache

    if _graph_cache is None:
        _graph_cache = build_workflow(
            WorkflowDeps(
                llm_service_getter=get_llm_service,
                search_knowledge_tool=search_knowledge_base,
                patient_service_getter=get_patient_service,
                session_factory_getter=get_session_factory,
            )
        )

    return _graph_cache


def reset_graph_cache() -> None:
    global _graph_cache
    _graph_cache = None


graph = get_graph()
