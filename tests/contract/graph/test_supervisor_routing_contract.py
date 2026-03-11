import pytest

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
    state: AgentState = {"messages": [], "next": next_value}

    assert route_supervisor(state) == expected
