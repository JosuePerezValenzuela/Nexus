from dataclasses import dataclass
from typing import Any, cast

from pydantic import BaseModel, Field

from app.graph.state import AgentState, SupervisorNext, merge_trace

options: tuple[SupervisorNext, ...] = ("DOCS_AGENT", "DATA_AGENT", "FINISH")


@dataclass(frozen=True)
class SupervisorContext:
    latest_human_text: str
    wants_patient_data: bool
    wants_medical_research: bool
    data_status: str | None
    patient_context_ready: bool
    data_already_requested: bool
    docs_already_consulted: bool


class RouteResponse(BaseModel):
    next: SupervisorNext = Field(
        description="El siguiente nodo o agente al que se debe llamar"
    )
    decision_reason: str = Field(
        min_length=1,
        description="Motivo corto y funcional de la decision tomada.",
    )


async def supervisor_node(state: AgentState) -> dict[str, Any]:
    try:
        result = decide_supervisor_route(state)
        next_node = result.next
        return {
            "next": next_node,
            "decision_reason": result.decision_reason,
            "trace": merge_trace(
                state,
                workflow_entry={
                    "node": "supervisor",
                    "decision": next_node,
                    "reason": result.decision_reason,
                },
            ),
        }
    except Exception:
        return {
            "next": "FINISH",
            "decision_reason": "supervisor_error",
            "trace": merge_trace(
                state,
                workflow_entry={
                    "node": "supervisor",
                    "decision": "FINISH",
                    "reason": "supervisor_error",
                },
            ),
        }


def decide_supervisor_route(state: AgentState) -> RouteResponse:
    workflow = _get_workflow_trace(state)
    context = _derive_supervisor_context(state, workflow)

    if _has_supervisor_loop(workflow):
        return RouteResponse(next="FINISH", decision_reason="loop_guard")

    if context.wants_patient_data:
        if context.data_status in {"ambiguous", "not_found", "invalid_query"}:
            return RouteResponse(
                next="FINISH",
                decision_reason=f"data_{context.data_status}",
            )
        if context.patient_context_ready:
            if context.wants_medical_research and not context.docs_already_consulted:
                return RouteResponse(
                    next="DOCS_AGENT",
                    decision_reason="patient_context_plus_research",
                )
            return RouteResponse(next="FINISH", decision_reason="patient_context_ready")
        if context.data_already_requested:
            return RouteResponse(next="FINISH", decision_reason="data_context_missing")
        return RouteResponse(next="DATA_AGENT", decision_reason="patient_data_required")

    if context.wants_medical_research:
        if context.docs_already_consulted:
            return RouteResponse(next="FINISH", decision_reason="docs_already_consulted")
        if context.patient_context_ready:
            return RouteResponse(
                next="DOCS_AGENT",
                decision_reason="patient_context_plus_research",
            )
        return RouteResponse(next="DOCS_AGENT", decision_reason="medical_research_requested")

    if context.docs_already_consulted:
        return RouteResponse(next="FINISH", decision_reason="docs_already_consulted")

    if context.patient_context_ready:
        return RouteResponse(next="FINISH", decision_reason="patient_context_ready")

    return RouteResponse(next="FINISH", decision_reason="no_actionable_intent")


def _derive_supervisor_context(
    state: AgentState,
    workflow: list[dict[str, Any]],
) -> SupervisorContext:
    messages = state.get("messages", [])
    evidence = state.get("evidence", {})
    data_evidence = evidence.get("data_agent")
    data_status = _read_data_status(data_evidence)
    latest_human_message = _get_latest_human_message(messages)
    latest_human_text = _message_text(latest_human_message).lower()

    return SupervisorContext(
        latest_human_text=latest_human_text,
        wants_patient_data=_wants_patient_data(latest_human_text),
        wants_medical_research=_wants_medical_research(latest_human_text),
        data_status=data_status,
        patient_context_ready=_has_patient_context(data_status, messages),
        data_already_requested=_data_already_requested(workflow),
        docs_already_consulted=_docs_already_consulted(workflow, messages),
    )


def _get_workflow_trace(state: AgentState) -> list[dict[str, Any]]:
    trace = state.get("trace", {})
    workflow = trace.get("workflow", [])
    return [dict(entry) for entry in workflow]


def _read_data_status(data_evidence: Any) -> str | None:
    if not isinstance(data_evidence, dict):
        return None

    evidence_dict = cast(dict[str, Any], data_evidence)
    status = evidence_dict.get("status")
    return status if isinstance(status, str) else None


def _get_latest_human_message(messages: list[Any]) -> Any | None:
    for message in reversed(messages):
        if _message_type(message) == "human":
            return message
    return None


def _message_text(message: Any | None) -> str:
    if message is None:
        return ""

    content = getattr(message, "content", "")
    return content if isinstance(content, str) else str(content)


def _message_type(message: Any) -> str | None:
    message_type = getattr(message, "type", None)
    return message_type if isinstance(message_type, str) else None


def _docs_already_consulted(workflow: list[dict[str, Any]], messages: list[Any]) -> bool:
    for entry in workflow:
        if entry.get("node") == "DOCS_AGENT" or entry.get("decision") == "DOCS_AGENT":
            return True

    for message in messages:
        if _message_type(message) != "ai":
            continue
        if _message_text(message).startswith("Respuesta del DOCS_AGENT"):
            return True

    return False


def _data_already_requested(workflow: list[dict[str, Any]]) -> bool:
    return any(
        entry.get("node") == "DATA_AGENT" or entry.get("decision") == "DATA_AGENT"
        for entry in workflow
    )


def _has_patient_context(data_status: str | None, messages: list[Any]) -> bool:
    if data_status == "success":
        return True

    for message in messages:
        if _message_type(message) != "ai":
            continue
        if _message_text(message).startswith("Respuesta del DATA_AGENT"):
            return True

    return False


def _has_supervisor_loop(workflow: list[dict[str, Any]]) -> bool:
    supervisor_decisions = [
        entry
        for entry in workflow
        if entry.get("node") == "supervisor" and entry.get("decision") in options
    ]
    return len(supervisor_decisions) >= 4


def _wants_patient_data(text: str) -> bool:
    if not text:
        return False

    patient_keywords = (
        "paciente",
        "historial",
        "ficha",
        "datos",
        "registro",
        "registros",
        "laboratorio",
        "resultado",
        "resultados",
        "mostrame",
        "muestrame",
        "ver ",
        "id ",
    )
    return any(keyword in text for keyword in patient_keywords)


def _wants_medical_research(text: str) -> bool:
    if not text:
        return False

    research_keywords = (
        "que es",
        "que significa",
        "explica",
        "guia",
        "guias",
        "protocolo",
        "protocolos",
        "literatura",
        "evidencia",
        "investiga",
        "investigar",
        "investigacion",
        "busca en",
        "segun",
        "criterios",
        "tratamiento",
        "manejo",
        "recomend",
        "es normal",
        "teor",
    )
    return any(keyword in text for keyword in research_keywords)
