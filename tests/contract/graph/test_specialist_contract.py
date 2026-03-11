import asyncio
from typing import Any, cast

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableLambda

from app.graph.nodes import specialist
from app.graph.state import AgentState


class _StubLLMService:
    llm: Any = cast(
        Any,
        RunnableLambda(lambda _: AIMessage(content="Respuesta final de prueba")),
    )


@pytest.mark.contract
def test_specialist_node_returns_expected_output_shape(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(specialist, "get_llm_service", lambda: _StubLLMService())

    state: AgentState = {
        "messages": [HumanMessage(content="Que es la prediabetes?")],
        "next": None,
    }

    result = cast(
        dict[str, list[Any]],
        asyncio.run(specialist.specialist_node(state)),  # pyright: ignore[reportUnknownArgumentType]
    )

    assert isinstance(result, dict)
    assert "messages" in result
    assert isinstance(result["messages"], list)
    assert len(result["messages"]) == 1
    assert str(result["messages"][0].content) == "Respuesta final de prueba"
