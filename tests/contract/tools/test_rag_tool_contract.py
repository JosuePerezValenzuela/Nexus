import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

import pytest

from app.graph.tools import rag


@dataclass
class _Doc:
    title: str
    source: str
    content: str


class _ContractKnowledgeService:
    def __init__(self, tracker: Any) -> None:
        self._tracker = tracker

    async def search_similarity(
        self,
        session: object,
        query: str,
        *,
        k: int,
        context_summary: str | None,
    ) -> list[_Doc]:
        self._tracker.events.append("service")
        self._tracker.service_calls += 1
        assert session is self._tracker.session
        assert query == "criterios prediabetes"
        assert k == 4
        assert context_summary == "HbA1c 6.2"
        return [
            _Doc(
                title="NICE",
                source="Guia UK",
                content="  Confirmar con HbA1c.  ",
            )
        ]


@pytest.mark.contract
def test_rag_tool_contract_response_and_session_boundary(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary

    monkeypatch.setattr(rag, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(
        rag,
        "get_knowledge_service",
        lambda: _ContractKnowledgeService(tracker),
    )

    rag_tool = cast(Any, rag.search_knowledge_base)

    result = cast(
        str,
        asyncio.run(
            rag_tool.ainvoke(
                {"query": "criterios prediabetes", "patient_context": "HbA1c 6.2"}
            )
        ),
    )

    assert "### Resultados de Busqueda para: 'criterios prediabetes'" in result
    assert "(Contexto aplicado: HbA1c 6.2)" in result
    assert "[Doc 1] NICE" in result
    assert "Fuente: Guia UK" in result
    assert "CONTENIDO:\nConfirmar con HbA1c." in result
    assert tracker.events == ["factory", "enter", "service", "exit"]
    assert tracker.factory_calls == 1
    assert tracker.enters == 1
    assert tracker.exits == 1
    assert tracker.service_calls == 1
