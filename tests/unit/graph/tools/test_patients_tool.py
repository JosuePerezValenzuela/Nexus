import asyncio
from collections.abc import Callable
from datetime import date
from typing import Any, cast

import pytest

from app.graph.tools import patients
from app.schemas.data_agent import (
    DataAgentLookupInput,
    DataAgentResult,
    DataAgentStatus,
    PatientCandidate,
    PatientPayload,
)


class _FakePatientService:
    def __init__(
        self,
        *,
        tracker: Any,
        result: DataAgentResult,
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
    ) -> DataAgentResult:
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
    fake_service = _FakePatientService(
        tracker=tracker,
        result=DataAgentResult(
            status=DataAgentStatus.SUCCESS,
            lookup=DataAgentLookupInput(name="Juan"),
            message=None,
            patient=PatientPayload(
                id=1,
                full_name="Juan Perez",
                birth_date=date(1990, 1, 10),
                age=35,
                gender="M",
                family_history=True,
                diagnosis="Prediabetes",
                current_medication="Metformina",
            ),
            records=[],
        ),
    )

    monkeypatch.setattr(patients, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(patients, "get_patient_service", lambda: fake_service)

    result = _invoke({"name": "Juan"})

    assert result.startswith("Respuesta del DATA_AGENT")
    assert "Juan Perez" in result
    assert fake_service.received == (tracker.session, "Juan", None)


@pytest.mark.unit
def test_patients_tool_invalid_query_returns_service_message(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary
    fake_service = _FakePatientService(
        tracker=tracker,
        result=DataAgentResult(
            status=DataAgentStatus.INVALID_QUERY,
            lookup=DataAgentLookupInput(),
            message="Debes proporcionar un nombre o un ID para buscar.",
        ),
    )

    monkeypatch.setattr(patients, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(patients, "get_patient_service", lambda: fake_service)

    result = _invoke({})

    assert result == "Debes proporcionar un nombre o un ID para buscar."
    assert fake_service.received == (tracker.session, None, None)


@pytest.mark.unit
def test_patients_tool_not_found_returns_textual_compatibility_message(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary
    fake_service = _FakePatientService(
        tracker=tracker,
        result=DataAgentResult(
            status=DataAgentStatus.NOT_FOUND,
            lookup=DataAgentLookupInput(name="Laura"),
            message="No se encontro ningun paciente con el nombre 'Laura'.",
        ),
    )

    monkeypatch.setattr(patients, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(patients, "get_patient_service", lambda: fake_service)

    result = _invoke({"name": "Laura"})

    assert result == "No se encontro ningun paciente con el nombre 'Laura'."
    assert fake_service.received == (tracker.session, "Laura", None)


@pytest.mark.unit
def test_patients_tool_ambiguous_result_renders_candidate_list(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary
    fake_service = _FakePatientService(
        tracker=tracker,
        result=DataAgentResult(
            status=DataAgentStatus.AMBIGUOUS,
            lookup=DataAgentLookupInput(name="Laura"),
            message=(
                "Encontre 2 pacientes con el nombre 'Laura' "
                "Por favor, se mas especifico (menciona el ID):"
            ),
            candidates=[
                PatientCandidate(id=7, full_name="Laura Gomez", age=37),
                PatientCandidate(id=9, full_name="Laura Diaz", age=41),
            ],
        ),
    )

    monkeypatch.setattr(patients, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(patients, "get_patient_service", lambda: fake_service)

    result = _invoke({"name": "Laura"})

    assert "Encontre 2 pacientes con el nombre 'Laura'" in result
    assert "ID: 7 | Nombre: Laura Gomez | Edad: 37 anos" in result
    assert "ID: 9 | Nombre: Laura Diaz | Edad: 41 anos" in result
    assert fake_service.received == (tracker.session, "Laura", None)


@pytest.mark.unit
def test_patients_tool_error_path_is_deterministic(
    monkeypatch: pytest.MonkeyPatch,
    fake_session_boundary: tuple[Any, Callable[[], Any]],
) -> None:
    tracker, session_factory = fake_session_boundary
    fake_service = _FakePatientService(
        tracker=tracker,
        result=DataAgentResult(
            status=DataAgentStatus.INVALID_QUERY,
            lookup=DataAgentLookupInput(name="Ana"),
            message="irrelevante",
        ),
        error=RuntimeError("fallo-paciente-controlado"),
    )

    monkeypatch.setattr(patients, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(patients, "get_patient_service", lambda: fake_service)

    with pytest.raises(RuntimeError, match="fallo-paciente-controlado"):
        _invoke({"name": "Ana"})
