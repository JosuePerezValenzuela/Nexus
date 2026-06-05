import inspect
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app.api import deps
from app.api.v1.endpoints import agent as agent_endpoint
from app.core.config import get_settings
from app.graph import workflow

pytestmark = pytest.mark.integration_light


class _FakeLLMService:
    llm: object = object()


def _build_compiled_graph(monkeypatch: pytest.MonkeyPatch, calls: list[str]) -> Any:
    routes = ["DOCS_AGENT", "DATA_AGENT", "FINISH"]
    route_idx = {"value": 0}

    async def fake_supervisor_node(_: dict[str, Any]) -> dict[str, str]:
        idx = min(route_idx["value"], len(routes) - 1)
        route = routes[idx]
        route_idx["value"] += 1
        calls.append(f"supervisor:{route}")
        return {"next": route, "decision_reason": f"route_{route.lower()}"}

    async def fake_specialist_node(_: dict[str, Any]) -> dict[str, list[AIMessage]]:
        calls.append("specialist")
        return {"messages": [AIMessage(content="Respuesta integrada de pruebas")]}  # type: ignore[arg-type]

    async def fake_safety_gate_node(_: dict[str, Any]) -> dict[str, Any]:
        calls.append("safety")
        return {
            "safety_meta": {
                "path": "pass_through",
                "reason_codes": [],
                "escalated": False,
                "sanitized": False,
            }
        }

    def fake_create_react_agent(model: object, tools: list[Any]) -> Any:
        _ = model

        class _FakeAgent:
            async def ainvoke(self, _: dict[str, Any]) -> dict[str, list[AIMessage]]:
                tool = tools[0]
                params = inspect.signature(tool).parameters
                if "query" in params:
                    tool_result = await tool(query="criterios diabetes")
                    calls.append("tool:docs")
                return {"messages": [AIMessage(content=str(tool_result))]}  # type: ignore[arg-type]

        return _FakeAgent()

    async def fake_docs_tool(query: str, patient_context: str | None = None) -> str:
        _ = patient_context
        return f"docs:{query}"

    def fake_build_data_agent_node(**_: Any) -> Any:
        async def _fake_data_agent_node(_: dict[str, Any]) -> dict[str, Any]:
            calls.append("node:data")
            return {"messages": [AIMessage(content="data:Ana")]}  # type: ignore[arg-type]

        return _fake_data_agent_node

    monkeypatch.setattr(workflow, "supervisor_node", fake_supervisor_node)
    monkeypatch.setattr(workflow, "specialist_node", fake_specialist_node)
    monkeypatch.setattr(workflow, "safety_gate_node", fake_safety_gate_node)
    monkeypatch.setattr(workflow, "create_react_agent", fake_create_react_agent)
    monkeypatch.setattr(workflow, "build_data_agent_node", fake_build_data_agent_node)

    return workflow.build_workflow(
        workflow.WorkflowDeps(
            llm_service_getter=lambda: _FakeLLMService(),
            search_knowledge_tool=fake_docs_tool,
            patient_service_getter=lambda: object(),
            session_factory_getter=lambda: object(),
        )
    )


def test_agent_endpoint_graph_provider_wires_nodes_and_tools(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    compiled_graph = _build_compiled_graph(monkeypatch, calls)
    monkeypatch.setattr(deps, "get_graph", lambda: compiled_graph)

    settings = get_settings()
    monkeypatch.setattr(settings, "SAFETY_GATE_ENABLED", True)
    monkeypatch.setattr(settings, "SAFETY_GATE_EXPOSE_METADATA", True)

    app = FastAPI()
    app.state.limiter = agent_endpoint.limiter
    app.include_router(agent_endpoint.router, prefix="/api/v1/agent")

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/agent/chat",
            json={"message": "Necesito orientacion para diabetes"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["response"] == "Respuesta integrada de pruebas"
    assert payload["safety"]["path"] == "pass_through"
    assert payload["safety"]["reason_codes"] == []
    assert calls == [
        "supervisor:DOCS_AGENT",
        "tool:docs",
        "supervisor:DATA_AGENT",
        "node:data",
        "supervisor:FINISH",
        "specialist",
        "safety",
    ]
