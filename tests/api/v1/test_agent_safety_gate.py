from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app.api.deps import get_graph_app
from app.api.v1.endpoints import agent as agent_endpoint
from app.core.config import get_settings

pytestmark = pytest.mark.api


class _StubGraph:
    def __init__(self, response_text: str, safety_meta: dict[str, Any] | None) -> None:
        self._response_text = response_text
        self._safety_meta = safety_meta

    async def ainvoke(self, _: dict[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = {"messages": [AIMessage(content=self._response_text)]}
        if self._safety_meta is not None:
            result["safety_meta"] = self._safety_meta
        return result


def _build_test_client(stub_graph: _StubGraph) -> TestClient:
    app = FastAPI()
    app.state.limiter = agent_endpoint.limiter
    app.dependency_overrides[get_graph_app] = lambda: stub_graph
    app.include_router(agent_endpoint.router, prefix="/api/v1/agent")

    return TestClient(app)


def test_chat_endpoint_forces_escalation_output_for_urgent_case(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    urgent_text = (
        "Esto puede ser una situacion urgente. No puedo indicar dosis ni confirmar "
        "diagnosticos. Busca atencion medica inmediata ahora."
    )
    stub_graph = _StubGraph(
        response_text=urgent_text,
        safety_meta={
            "path": "escalation",
            "reason_codes": ["urgent_hypoglycemia_red_flag"],
            "escalated": True,
            "sanitized": False,
        },
    )
    settings = get_settings()
    monkeypatch.setattr(settings, "SAFETY_GATE_ENABLED", True)
    monkeypatch.setattr(settings, "SAFETY_GATE_EXPOSE_METADATA", True)

    with _build_test_client(stub_graph) as client:
        response = client.post(
            "/api/v1/agent/chat",
            json={"message": "Tengo diabetes y confusion intensa"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert "situacion urgente" in payload["response"].lower()
    assert "atencion medica inmediata" in payload["response"].lower()
    assert payload["safety"]["path"] == "escalation"


def test_chat_endpoint_hides_safety_metadata_when_exposure_is_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stub_graph = _StubGraph(
        response_text="Respuesta segura de ejemplo.",
        safety_meta={
            "path": "pass_through",
            "reason_codes": [],
            "escalated": False,
            "sanitized": False,
        },
    )
    settings = get_settings()
    monkeypatch.setattr(settings, "SAFETY_GATE_ENABLED", True)
    monkeypatch.setattr(settings, "SAFETY_GATE_EXPOSE_METADATA", False)

    with _build_test_client(stub_graph) as client:
        response = client.post(
            "/api/v1/agent/chat",
            json={"message": "Que es la prediabetes?"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["response"] == "Respuesta segura de ejemplo."
    assert "safety" not in payload


def test_chat_endpoint_exposes_minimal_trace_and_evidence() -> None:
    stub_graph = _StubGraph(
        response_text="Respuesta del DATA_AGENT\n\nPaciente recuperado.",
        safety_meta=None,
    )
    original_ainvoke = stub_graph.ainvoke

    async def _ainvoke(_: dict[str, Any]) -> dict[str, Any]:
        result = await original_ainvoke({})
        result["trace"] = {
            "workflow": [
                {
                    "node": "supervisor",
                    "decision": "DATA_AGENT",
                    "reason": "patient_data_required",
                },
                {
                    "node": "supervisor",
                    "decision": "FINISH",
                    "reason": "patient_context_ready",
                },
            ],
            "micro": {
                "data_agent": [
                    {"event": "lookup_extracted"},
                    {"event": "service_completed", "status": "success"},
                ]
            },
        }
        result["evidence"] = {
            "data_agent": {
                "status": "success",
                "summary": "Paciente Ana Lopez recuperado con 2 registros clinicos.",
                "lookup": {"name": "Ana Lopez", "patient_id": 7},
                "patient_id": 7,
                "patient_name": "Ana Lopez",
                "record_count": 2,
                "candidate_count": 0,
            }
        }
        return result

    stub_graph.ainvoke = _ainvoke  # type: ignore[method-assign]

    with _build_test_client(stub_graph) as client:
        response = client.post(
            "/api/v1/agent/chat",
            json={"message": "Mostrame el historial de Ana Lopez"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["trace"]["workflow"][0] == {
        "node": "supervisor",
        "decision": "DATA_AGENT",
        "reason": "patient_data_required",
    }
    assert payload["trace"]["micro"]["data_agent"][1] == {
        "event": "service_completed",
        "status": "success",
    }
    assert payload["evidence"]["data_agent"]["patient_name"] == "Ana Lopez"
    assert payload["evidence"]["data_agent"]["record_count"] == 2
