from collections.abc import Callable
from typing import Any, cast

from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from app.graph.state import AgentState, merge_artifacts, merge_evidence, merge_trace
from app.schemas.data_agent import DataAgentLookupInput, DataAgentResult, render_data_agent_result

EXTRACTION_PROMPT = (
    "Eres el extractor estructurado del DATA_AGENT de Nexus Health.\n"
    "Extrae un objeto JSON valido para DataAgentLookupInput a partir del mensaje del usuario.\n"
    "Reglas:\n"
    "- Usa patient_id solo si el usuario menciona un ID explicito.\n"
    "- Usa name solo si el usuario menciona un nombre identificable del paciente.\n"
    "- No inventes valores.\n"
    "- Si falta un dato, devuelve null en ese campo."
)

prompt = ChatPromptTemplate.from_messages(  # type: ignore
    [
        ("system", EXTRACTION_PROMPT),
        MessagesPlaceholder(variable_name="messages"),
        ("system", "Devuelve solo el objeto JSON solicitado."),
    ]
)


def build_data_agent_node(
    llm_service_getter: Callable[[], Any],
    patient_service_getter: Callable[[], Any],
    session_factory_getter: Callable[[], Any],
) -> Callable[[AgentState], Any]:
    async def data_agent_node(state: AgentState) -> dict[str, Any]:
        extraction_chain = prompt | llm_service_getter().llm.with_structured_output(  # type: ignore
            DataAgentLookupInput, method="json_mode"
        )

        trace_state: AgentState = state
        trace = merge_trace(
            trace_state,
            workflow_entry={
                "node": "DATA_AGENT",
                "decision": "invoke",
                "reason": "patient_lookup",
            },
            data_agent_entry={"event": "lookup_extraction_started"},
        )

        try:
            lookup = cast(
                DataAgentLookupInput,
                await extraction_chain.ainvoke(state),  # type: ignore[arg-type]
            )
            trace_state = {**state, "trace": trace}
            trace = merge_trace(
                trace_state,
                data_agent_entry={
                    "event": "lookup_extracted",
                    "detail": _describe_lookup(lookup),
                },
            )
        except Exception:
            lookup = DataAgentLookupInput()
            trace_state = {**state, "trace": trace}
            trace = merge_trace(
                trace_state,
                data_agent_entry={"event": "lookup_extraction_failed"},
            )

        session_factory = session_factory_getter()
        patient_service = patient_service_getter()

        async with session_factory() as session:
            result = cast(
                DataAgentResult,
                await patient_service.get_patient_history(
                    session,
                    name_query=lookup.name,
                    patient_id=lookup.patient_id,
                ),
            )

        rendered_report = render_data_agent_result(result)
        trace_state = {**state, "trace": trace}
        trace = merge_trace(
            trace_state,
            data_agent_entry={
                "event": "service_completed",
                "status": result.status.value,
            },
        )

        artifacts = merge_artifacts(
            {**state, "trace": trace},
            data_agent_artifact={
                "lookup": lookup.model_dump(exclude_none=False),
                "result": result.model_dump(mode="json"),
                "report_text": rendered_report,
            },
        )

        patient = result.patient
        evidence = merge_evidence(
            {**state, "trace": trace, "artifacts": artifacts},
            data_agent_evidence={
                "status": result.status.value,
                "summary": result.message or _build_data_agent_summary(result),
                "lookup": lookup.model_dump(exclude_none=False),
                "patient_id": patient.id if patient is not None else None,
                "patient_name": patient.full_name if patient is not None else None,
                "record_count": len(result.records),
                "candidate_count": len(result.candidates),
            },
        )

        return {
            "messages": [AIMessage(content=rendered_report)],
            "trace": trace,
            "artifacts": artifacts,
            "evidence": evidence,
        }

    return data_agent_node


def _build_data_agent_summary(result: DataAgentResult) -> str:
    if result.patient is None:
        return "Busqueda de paciente completada sin un registro clinico unico."

    record_count = len(result.records)
    record_label = "registro clinico" if record_count == 1 else "registros clinicos"
    return (
        f"Paciente {result.patient.full_name} recuperado con "
        f"{record_count} {record_label}."
    )


def _describe_lookup(lookup: DataAgentLookupInput) -> str:
    if lookup.patient_id is not None and lookup.name:
        return "name_and_patient_id"
    if lookup.patient_id is not None:
        return "patient_id_only"
    if lookup.name:
        return "name_only"
    return "empty_lookup"
