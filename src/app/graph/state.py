from typing import Annotated, Any, Literal, NotRequired, TypedDict, cast

from langgraph.graph.message import add_messages  # type: ignore

type SupervisorNext = Literal["DOCS_AGENT", "DATA_AGENT", "FINISH"]


class WorkflowTraceEntry(TypedDict):
    node: str
    decision: str
    reason: str


class DataAgentMicroTraceEntry(TypedDict, total=False):
    event: str
    status: str
    detail: str


class DataAgentMicroTrace(TypedDict, total=False):
    data_agent: list[DataAgentMicroTraceEntry]


class AgentTrace(TypedDict, total=False):
    workflow: list[WorkflowTraceEntry]
    micro: DataAgentMicroTrace


class DataAgentArtifact(TypedDict, total=False):
    lookup: dict[str, Any]
    result: dict[str, Any]
    report_text: str


class AgentArtifacts(TypedDict, total=False):
    data_agent: DataAgentArtifact


class DataAgentEvidence(TypedDict, total=False):
    status: str
    summary: str
    lookup: dict[str, Any]
    patient_id: int | None
    patient_name: str | None
    record_count: int
    candidate_count: int


class AgentEvidence(TypedDict, total=False):
    data_agent: DataAgentEvidence


class AgentState(TypedDict):
    # add_messages es el Reducer: concatena en lugar de sobreescribir
    messages: Annotated[list[Any], add_messages]

    # Nuevo campo next para el supervisor y su siguiente paso
    next: SupervisorNext | None
    decision_reason: NotRequired[str | None]

    # Resultado opcional de safety gate para trazabilidad
    safety_meta: NotRequired[dict[str, Any]]
    trace: NotRequired[AgentTrace]
    artifacts: NotRequired[AgentArtifacts]
    evidence: NotRequired[AgentEvidence]


def merge_trace(
    state: AgentState,
    workflow_entry: WorkflowTraceEntry | None = None,
    data_agent_entry: DataAgentMicroTraceEntry | None = None,
) -> AgentTrace:
    current_trace = state.get("trace", {})
    merged_trace: AgentTrace = {}

    workflow = list(current_trace.get("workflow", []))
    if workflow_entry is not None:
        workflow.append(workflow_entry)
    if workflow:
        merged_trace["workflow"] = workflow

    current_micro = current_trace.get("micro", {})
    data_agent_events = list(current_micro.get("data_agent", []))
    if data_agent_entry is not None:
        data_agent_events.append(data_agent_entry)
    if data_agent_events:
        merged_trace["micro"] = {"data_agent": data_agent_events}

    return merged_trace


def merge_artifacts(
    state: AgentState,
    data_agent_artifact: DataAgentArtifact | None = None,
) -> AgentArtifacts:
    current_artifacts = state.get("artifacts", {})
    merged_artifacts = cast(AgentArtifacts, dict(current_artifacts))

    if data_agent_artifact is not None:
        merged_artifacts["data_agent"] = data_agent_artifact

    return merged_artifacts


def merge_evidence(
    state: AgentState,
    data_agent_evidence: DataAgentEvidence | None = None,
) -> AgentEvidence:
    current_evidence = state.get("evidence", {})
    merged_evidence = cast(AgentEvidence, dict(current_evidence))

    if data_agent_evidence is not None:
        merged_evidence["data_agent"] = data_agent_evidence

    return merged_evidence
