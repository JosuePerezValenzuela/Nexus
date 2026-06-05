import asyncio
from datetime import date
from typing import Any

import pytest

from app.models.patient import ClinicalRecord, Patient
from app.schemas.data_agent import DataAgentStatus
from app.services.patient_service import PatientService

pytestmark = pytest.mark.unit


class _FakeExecResult:
    def __init__(
        self,
        *,
        first_result: Patient | None = None,
        all_results: list[Patient] | None = None,
    ) -> None:
        self._first_result = first_result
        self._all_results = all_results or []

    def first(self) -> Patient | None:
        return self._first_result

    def all(self) -> list[Patient]:
        return self._all_results


class _FakeSession:
    def __init__(self, results: list[_FakeExecResult]) -> None:
        self._results = results
        self.statements: list[Any] = []

    async def exec(self, statement: Any) -> _FakeExecResult:
        self.statements.append(statement)
        if not self._results:
            raise AssertionError("Unexpected session.exec call")
        return self._results.pop(0)


def _make_patient(
    *,
    patient_id: int | None,
    full_name: str,
    birth_date: date,
) -> Patient:
    patient = Patient(
        id=patient_id,
        full_name=full_name,
        birth_date=birth_date,
        gender="F",
        family_history=False,
        diagnosis="Prediabetes",
        current_medication=None,
    )
    patient.records = []
    return patient


def test_get_patient_history_uses_partial_name_search() -> None:
    service = PatientService()
    session = _FakeSession([_FakeExecResult(all_results=[])])

    result = asyncio.run(
        service.get_patient_history(session, name_query="  Ana  ")
    )

    assert result.status is DataAgentStatus.NOT_FOUND
    assert result.lookup.name == "Ana"
    compiled = session.statements[0].compile()
    assert "%Ana%" in compiled.params.values()


def test_get_patient_history_returns_invalid_query_for_blank_name() -> None:
    service = PatientService()
    session = _FakeSession([])

    result = asyncio.run(service.get_patient_history(session, name_query="   "))

    assert result.status is DataAgentStatus.INVALID_QUERY
    assert result.lookup.name is None
    assert result.message == "Debes proporcionar un nombre o un ID para buscar."
    assert session.statements == []


def test_get_patient_history_prioritizes_patient_id_without_name_fallback() -> None:
    service = PatientService()
    session = _FakeSession([_FakeExecResult(first_result=None)])

    result = asyncio.run(
        service.get_patient_history(
            session,
            name_query="Ana Lopez",
            patient_id=999,
        )
    )

    assert result.status is DataAgentStatus.NOT_FOUND
    assert result.lookup.name == "Ana Lopez"
    assert result.lookup.patient_id == 999
    assert result.message == "Error: No existe ningun paciente con el ID 999"
    assert len(session.statements) == 1


def test_get_patient_history_returns_ambiguous_candidates() -> None:
    service = PatientService()
    session = _FakeSession(
        [
            _FakeExecResult(
                all_results=[
                    _make_patient(
                        patient_id=7,
                        full_name="Laura Gomez",
                        birth_date=date(1988, 5, 17),
                    ),
                    _make_patient(
                        patient_id=9,
                        full_name="Laura Diaz",
                        birth_date=date(1984, 3, 8),
                    ),
                ]
            )
        ]
    )

    result = asyncio.run(service.get_patient_history(session, name_query="Laura"))

    assert result.status is DataAgentStatus.AMBIGUOUS
    assert result.lookup.name == "Laura"
    assert result.patient is None
    assert [candidate.id for candidate in result.candidates] == [7, 9]
    assert "Encontre 2 pacientes con el nombre 'Laura'" in (result.message or "")


def test_get_patient_history_requires_persisted_patient_id_in_payload() -> None:
    service = PatientService()
    patient = _make_patient(
        patient_id=None,
        full_name="Paciente Sin Id",
        birth_date=date(1990, 1, 1),
    )
    patient.records = [
        ClinicalRecord(
            id=1,
            date=date(2025, 1, 1),
            fasting_glucose=100,
            post_prandial_glucose=None,
            hba1c=6.1,
            weight_kg=70,
            height_cm=170,
            waist_circumference=None,
            notes=None,
            patient_id=None,
        )
    ]
    session = _FakeSession([_FakeExecResult(first_result=patient)])

    with pytest.raises(ValueError, match="persisted id"):
        asyncio.run(
            service.get_patient_history(
                session,
                name_query="Paciente Sin Id",
                patient_id=999,
            )
        )
