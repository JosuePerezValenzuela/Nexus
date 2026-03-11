import asyncio
from collections.abc import Callable
from typing import Any, cast

import pytest

from app.graph.tools import patients


class _ContractPatientService:
    def __init__(self, tracker: Any) -> None:
        self._tracker = tracker

    async def get_patient_history(
        self,
        session: object,
        *,
        name_query: str | None,
        patient_id: int | None,
    ) -> str:
        self._tracker.events.append("service")
        self._tracker.service_calls += 1
        assert session is self._tracker.session
        assert name_query == "Laura"
        assert patient_id == 7
        return "## FICHA DEL PACIENTE (ID: 7**\n)\nNombre: Laura"


@pytest.mark.contract
def test_patients_tool_contract_response_and_session_boundary(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary

    monkeypatch.setattr(patients, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(
        patients,
        "get_patient_service",
        lambda: _ContractPatientService(tracker),
    )

    patient_tool = cast(Any, patients.lookup_patient_history)

    result = cast(
        str,
        asyncio.run(
            patient_tool.ainvoke({"name": "Laura", "patient_id": 7})
        ),
    )

    assert result == "## FICHA DEL PACIENTE (ID: 7**\n)\nNombre: Laura"
    assert tracker.events == ["factory", "enter", "service", "exit"]
    assert tracker.factory_calls == 1
    assert tracker.enters == 1
    assert tracker.exits == 1
    assert tracker.service_calls == 1
