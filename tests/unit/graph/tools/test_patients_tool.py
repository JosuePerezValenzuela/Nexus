import asyncio
from collections.abc import Callable
from typing import Any, cast

import pytest

from app.graph.tools import patients


class _FakePatientService:
    def __init__(
        self,
        *,
        tracker: Any,
        result: str = "",
        error: Exception | None = None,
    ) -> None:
        self._tracker = tracker
        self._result = result
        self._error = error
        self.received: tuple[object, str | None, int | None] | None = None

    async def get_patient_history(
        self,
        session: object,
        *,
        name_query: str | None,
        patient_id: int | None,
    ) -> str:
        self._tracker.events.append("service")
        self._tracker.service_calls += 1
        self.received = (session, name_query, patient_id)
        if self._error is not None:
            raise self._error
        return self._result


def _invoke(payload: dict[str, object]) -> str:
    patient_tool = cast(Any, patients.lookup_patient_history)
    return cast(str, asyncio.run(patient_tool.ainvoke(payload)))


@pytest.mark.unit
def test_patients_tool_success_path_uses_providers(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary
    fake_service = _FakePatientService(tracker=tracker, result="historial-ok")

    monkeypatch.setattr(patients, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(patients, "get_patient_service", lambda: fake_service)

    result = _invoke({"name": "Juan"})

    assert result == "historial-ok"
    assert fake_service.received == (tracker.session, "Juan", None)


@pytest.mark.unit
def test_patients_tool_empty_path_returns_service_response_as_is(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary
    fake_service = _FakePatientService(tracker=tracker, result="")

    monkeypatch.setattr(patients, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(patients, "get_patient_service", lambda: fake_service)

    result = _invoke({"patient_id": 1})

    assert result == ""
    assert fake_service.received == (tracker.session, None, 1)


@pytest.mark.unit
def test_patients_tool_error_path_is_deterministic(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary
    fake_service = _FakePatientService(
        tracker=tracker,
        error=RuntimeError("fallo-paciente-controlado"),
    )

    monkeypatch.setattr(patients, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(patients, "get_patient_service", lambda: fake_service)

    with pytest.raises(RuntimeError, match="fallo-paciente-controlado"):
        _invoke({"name": "Ana"})
