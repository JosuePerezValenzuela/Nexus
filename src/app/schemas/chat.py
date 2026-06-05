from pydantic import BaseModel, Field

from app.schemas.data_agent import DataAgentLookupInput
from app.schemas.safety import SafetyPath, SafetyReasonCode


def _default_reason_codes() -> list[SafetyReasonCode]:
    return []


def _default_workflow_trace() -> list["ChatWorkflowTraceEntry"]:
    return []


def _default_data_agent_trace() -> list["ChatDataAgentTraceEntry"]:
    return []


class ChatRequest(BaseModel):
    message: str


class ChatSafetyMeta(BaseModel):
    path: SafetyPath
    reason_codes: list[SafetyReasonCode] = Field(default_factory=_default_reason_codes)
    escalated: bool = False
    sanitized: bool = False


class ChatWorkflowTraceEntry(BaseModel):
    node: str
    decision: str
    reason: str


class ChatDataAgentTraceEntry(BaseModel):
    event: str
    status: str | None = None
    detail: str | None = None


class ChatMicroTrace(BaseModel):
    data_agent: list[ChatDataAgentTraceEntry] = Field(
        default_factory=_default_data_agent_trace
    )


class ChatTrace(BaseModel):
    workflow: list[ChatWorkflowTraceEntry] = Field(default_factory=_default_workflow_trace)
    micro: ChatMicroTrace | None = None


class ChatDataAgentEvidence(BaseModel):
    status: str
    summary: str
    lookup: DataAgentLookupInput
    patient_id: int | None = None
    patient_name: str | None = None
    record_count: int = 0
    candidate_count: int = 0


class ChatEvidence(BaseModel):
    data_agent: ChatDataAgentEvidence | None = None


class ChatResponse(BaseModel):
    response: str
    safety: ChatSafetyMeta | None = None
    trace: ChatTrace | None = None
    evidence: ChatEvidence | None = None
