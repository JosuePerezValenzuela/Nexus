import asyncio
from datetime import date
from typing import Any, cast

import pytest
from langchain_core.messages import HumanMessage

from app.graph.nodes import data_agent
from app.graph.state import AgentState
from app.schemas.data_agent import (
    ClinicalRecordPayload,
    DataAgentLookupInput,
    DataAgentResult,
    DataAgentStatus,
    PatientPayload,
)


class _StubChain:
    def __init__(self, lookup: DataAgentLookupInput) -> None:
        self._lookup = lookup

    async def ainvoke(self, _: dict[str, object]) -> DataAgentLookupInput:
        return self._lookup


class _StubPrompt:
    def __init__(self, chain: _StubChain) -> None:
        self._chain = chain

    def __or__(self, _: object) -> _StubChain:
        return self._chain


class _StubLLM:
    def with_structured_output(self, *_: object, **__: object) -> object:
        return object()


class _StubLLMService:
    llm = _StubLLM()


class _FakePatientService:
    def __init__(self, result: DataAgentResult) -> None:
        self.result = result
        self.calls: list[tuple[str | None, int | None]] = []

    async def get_patient_history(
        self,
        session: object,
        name_query: str | None = None,
        patient_id: int | None = None,
    ) -> DataAgentResult:
        _ = session
        self.calls.append((name_query, patient_id))
        return self.result


class _FakeSessionContext:
    async def __aenter__(self) -> object:
        return object()

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        _ = (exc_type, exc, tb)


def _session_factory() -> _FakeSessionContext:
    return _FakeSessionContext()


@pytest.mark.contract
def test_data_agent_node_extracts_lookup_calls_service_and_stores_trace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lookup = DataAgentLookupInput(name="Ana Lopez", patient_id=7)
    monkeypatch.setattr(data_agent, "prompt", _StubPrompt(_StubChain(lookup)))

    service_result = DataAgentResult(
        status=DataAgentStatus.SUCCESS,
        lookup=lookup,
        patient=PatientPayload(
            id=7,
            full_name="Ana Lopez",
            birth_date=date(1990, 5, 10),
            age=35,
            gender="F",
            family_history=True,
            diagnosis="Diabetes tipo 2",
            current_medication="Metformina",
        ),
        records=[
            ClinicalRecordPayload(
                date=date(2026, 5, 1),
                fasting_glucose=118,
                post_prandial_glucose=154,
                hba1c=6.8,
                weight_kg=72.0,
                bmi=27.1,
                notes="Control estable",
            )
        ],
    )
    fake_service = _FakePatientService(service_result)

    node = data_agent.build_data_agent_node(
        llm_service_getter=lambda: _StubLLMService(),
        patient_service_getter=lambda: fake_service,
        session_factory_getter=lambda: _session_factory,
    )

    state: AgentState = {
        "messages": [HumanMessage(content="Mostrame el historial de Ana Lopez, ID 7")],
        "next": None,
    }

    result = cast(dict[str, Any], asyncio.run(node(state)))

    assert fake_service.calls == [("Ana Lopez", 7)]
    assert str(result["messages"][0].content).startswith("Respuesta del DATA_AGENT")

    trace = cast(dict[str, Any], result["trace"])
    assert trace["workflow"] == [{"node": "DATA_AGENT", "decision": "invoke"}]
    assert trace["micro"]["data_agent"][0]["event"] == "lookup_extraction_started"
    assert trace["micro"]["data_agent"][1]["event"] == "lookup_extracted"
    assert trace["micro"]["data_agent"][2] == {
        "event": "service_completed",
        "status": "success",
    }

    artifacts = cast(dict[str, Any], result["artifacts"])
    assert artifacts["data_agent"]["lookup"] == {"name": "Ana Lopez", "patient_id": 7}
    assert artifacts["data_agent"]["result"]["status"] == "success"

    evidence = cast(dict[str, Any], result["evidence"])
    assert evidence["data_agent"] == {
        "status": "success",
        "summary": "Paciente Ana Lopez recuperado con 1 registros clinicos.",
        "lookup": {"name": "Ana Lopez", "patient_id": 7},
        "patient_id": 7,
        "patient_name": "Ana Lopez",
        "record_count": 1,
        "candidate_count": 0,
    }
