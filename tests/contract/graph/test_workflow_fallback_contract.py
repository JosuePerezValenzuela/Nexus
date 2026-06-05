import asyncio
from typing import Any, cast

import pytest

from app.graph.nodes import supervisor


@pytest.mark.contract
def test_supervisor_node_returns_finish_when_decision_builder_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _boom(_: dict[str, object]) -> object:
        raise RuntimeError("decision failed")

    monkeypatch.setattr(supervisor, "decide_supervisor_route", _boom)
    coroutine = cast(Any, supervisor.supervisor_node({"messages": [], "next": None}))
    result = cast(dict[str, Any], asyncio.run(coroutine))

    assert result["next"] == "FINISH"
    assert result["decision_reason"] == "supervisor_error"
    assert result["trace"]["workflow"][0] == {
        "node": "supervisor",
        "decision": "FINISH",
        "reason": "supervisor_error",
    }
