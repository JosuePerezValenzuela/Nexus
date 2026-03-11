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


class _FakeKnowledgeService:
    def __init__(
        self,
        *,
        tracker: Any,
        results: list[_Doc] | None = None,
        error: Exception | None = None,
    ) -> None:
        self._tracker = tracker
        self._results = results or []
        self._error = error
        self.received: tuple[object, str, int, str | None] | None = None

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
        self.received = (session, query, k, context_summary)
        if self._error is not None:
            raise self._error
        return self._results


def _invoke(payload: dict[str, object]) -> str:
    rag_tool = cast(Any, rag.search_knowledge_base)
    return cast(str, asyncio.run(rag_tool.ainvoke(payload)))


@pytest.mark.unit
def test_rag_tool_success_path_uses_providers_and_formats_response(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary
    fake_service = _FakeKnowledgeService(
        tracker=tracker,
        results=[
            _Doc(
                title="ADA 2025",
                source="Guia",
                content=" Usar HbA1c para tamizaje. ",
            ),
        ],
    )

    monkeypatch.setattr(rag, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(rag, "get_knowledge_service", lambda: fake_service)

    result = _invoke({"query": "criterios diabetes", "patient_context": "HbA1c 6.6"})

    assert "### Resultados de Busqueda para: 'criterios diabetes'" in result
    assert "(Contexto aplicado: HbA1c 6.6)" in result
    assert "[Doc 1] ADA 2025" in result
    assert "Fuente: Guia" in result
    assert "CONTENIDO:\nUsar HbA1c para tamizaje." in result
    assert fake_service.received == (
        tracker.session,
        "criterios diabetes",
        4,
        "HbA1c 6.6",
    )


@pytest.mark.unit
def test_rag_tool_empty_path_returns_guardrail_message(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary
    fake_service = _FakeKnowledgeService(tracker=tracker, results=[])

    monkeypatch.setattr(rag, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(rag, "get_knowledge_service", lambda: fake_service)

    result = _invoke({"query": "tema inexistente"})

    assert result.startswith("SISTEMA: No se encontro informacion relevante")
    assert "NO VUELVAS A BUSCAR" in result
    assert "No hay informacion en los documentos" in result


@pytest.mark.unit
def test_rag_tool_error_path_returns_deterministic_message(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary
    fake_service = _FakeKnowledgeService(
        tracker=tracker,
        error=RuntimeError("fallo-controlado"),
    )

    monkeypatch.setattr(rag, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(rag, "get_knowledge_service", lambda: fake_service)

    result = _invoke({"query": "hipertension"})

    assert result == " Error tecnico al consultar KnowledgeBase: fallo-controlado"
