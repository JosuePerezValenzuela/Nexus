import asyncio
from typing import cast

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.graph.nodes.supervisor import decide_supervisor_route, supervisor_node
from app.graph.state import AgentState
from app.graph.workflow import route_supervisor


@pytest.mark.contract
@pytest.mark.parametrize(
    ("next_value", "expected"),
    [
        ("DOCS_AGENT", "DOCS_AGENT"),
        ("DATA_AGENT", "DATA_AGENT"),
        ("FINISH", "FINISH"),
        (None, "FINISH"),
        ("", "FINISH"),
    ],
)
def test_route_supervisor_contract(next_value: str | None, expected: str) -> None:
    state = cast(AgentState, {"messages": [], "next": next_value})

    assert route_supervisor(state) == expected


@pytest.mark.contract
@pytest.mark.parametrize(
    ("state", "expected_next", "expected_reason"),
    cast(list[tuple[AgentState, str, str]], [
        (
            {
                "messages": [HumanMessage(content="Mostrame el historial del paciente")],
                "next": None,
            },
            "DATA_AGENT",
            "patient_data_required",
        ),
        (
            {
                "messages": [HumanMessage(content="Mostrame el historial del paciente")],
                "next": None,
                "evidence": {"data_agent": {"status": "ambiguous"}},
            },
            "FINISH",
            "data_ambiguous",
        ),
        (
            {
                "messages": [HumanMessage(content="Que es la prediabetes?")],
                "next": None,
            },
            "DOCS_AGENT",
            "medical_research_requested",
        ),
        (
            {
                "messages": [HumanMessage(content="Mostrame el paciente y busca guias")],
                "next": None,
                "evidence": {"data_agent": {"status": "success"}},
            },
            "DOCS_AGENT",
            "patient_context_plus_research",
        ),
        (
            {
                "messages": [
                    HumanMessage(content="Que es la prediabetes?"),
                    AIMessage(content="Respuesta del DOCS_AGENT\n\nResumen."),
                ],
                "next": None,
            },
            "FINISH",
            "docs_already_consulted",
        ),
        (
            {
                "messages": [HumanMessage(content="Que es la prediabetes?")],
                "next": None,
                "trace": {
                    "workflow": [
                        {
                            "node": "DOCS_AGENT",
                            "decision": "invoke",
                            "reason": "medical_research",
                        }
                    ]
                },
            },
            "FINISH",
            "docs_already_consulted",
        ),
        (
            {
                "messages": [
                    HumanMessage(content="Mostrame el historial del paciente"),
                    AIMessage(content="Respuesta del DATA_AGENT\n\nPaciente recuperado."),
                ],
                "next": None,
            },
            "FINISH",
            "patient_context_ready",
        ),
    ]),
)
def test_supervisor_decision_contract(
    state: AgentState,
    expected_next: str,
    expected_reason: str,
) -> None:
    result = decide_supervisor_route(state)

    assert result.next == expected_next
    assert result.decision_reason == expected_reason


@pytest.mark.contract
def test_supervisor_node_returns_trace_with_reason() -> None:
    state: AgentState = {
        "messages": [HumanMessage(content="Mostrame el historial del paciente")],
        "next": None,
    }

    result = asyncio.run(supervisor_node(state))

    assert result["next"] == "DATA_AGENT"
    assert result["decision_reason"] == "patient_data_required"
    assert result["trace"]["workflow"][0] == {
        "node": "supervisor",
        "decision": "DATA_AGENT",
        "reason": "patient_data_required",
    }
