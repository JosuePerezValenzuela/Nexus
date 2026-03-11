from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from langchain_core.messages import BaseMessage, SystemMessage
from langgraph.graph import END, START, StateGraph  # type: ignore
from langgraph.prebuilt import create_react_agent  # type: ignore

from app.graph.nodes.safety_gate import safety_gate_node
from app.graph.nodes.specialist import specialist_node
from app.graph.nodes.supervisor import supervisor_node
from app.graph.prompt import MEDICAL_AGENT_PROMPT, PATIENT_WORKER_PROMPT
from app.graph.state import AgentState
from app.graph.tools.patients import lookup_patient_history
from app.graph.tools.rag import search_knowledge_base
from app.services.llm_service import get_llm_service

# --- DEFINICION DE WORKERS (SUB-GRAFOS) ---
# En lugar de nodos simples, creamos agents ReAct completos par cada especialista
# Esto asegura que ellos mismos ejecuten sus herramientas y devuelvan el resultado

@dataclass(frozen=True)
class WorkflowDeps:
    llm_service_getter: Callable[[], Any]
    search_knowledge_tool: Any
    lookup_patient_tool: Any

def route_supervisor(
    state: AgentState,
) -> Literal["DOCS_AGENT", "DATA_AGENT", "FINISH"]:
    """
    Función de enrutamiento segura.
    Reemplaza la lambda para evitar errores de tipo si 'next' es None.
    """
    next_node = state.get("next")

    # Mapeo de seguridad: Si el supervisor falló o mandó FINISH -> END
    if next_node == "FINISH" or not next_node:
        return "FINISH"

    # Si devuelve DOCS_AGENT o DATA_AGENT
    return next_node  # type: ignore


def build_workflow(deps: WorkflowDeps) -> Any:
    docs_agent: Any = None
    data_agent: Any = None

    def get_docs_agent() -> Any:
        nonlocal docs_agent
        if docs_agent is None:
            docs_agent = create_react_agent(  # type: ignore
                model=deps.llm_service_getter().llm,
                tools=[deps.search_knowledge_tool],
            )
        return docs_agent

    def get_data_agent() -> Any:
        nonlocal data_agent
        if data_agent is None:
            data_agent = create_react_agent(  # type: ignore
                model=deps.llm_service_getter().llm,
                tools=[deps.lookup_patient_tool],
            )
        return data_agent

    async def call_docs_agent(state: AgentState) -> dict[str, Any]:
        sys_msg = SystemMessage(content=MEDICAL_AGENT_PROMPT)
        inputs = {"messages": [sys_msg] + state["messages"]}
        result = await get_docs_agent().ainvoke(inputs)  # type: ignore
        last_message: BaseMessage = result["messages"][-1]
        return {"messages": [last_message]}

    async def call_data_agent(state: AgentState) -> dict[str, Any]:
        sys_msg = SystemMessage(content=PATIENT_WORKER_PROMPT)
        inputs = {"messages": [sys_msg] + state["messages"]}
        result = await get_data_agent().ainvoke(inputs)  # type: ignore
        last_message: BaseMessage = result["messages"][-1]
        return {"messages": [last_message]}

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
                lookup_patient_tool=lookup_patient_history,
            )
        )

    return _graph_cache


def reset_graph_cache() -> None:
    global _graph_cache
    _graph_cache = None


graph = get_graph()
