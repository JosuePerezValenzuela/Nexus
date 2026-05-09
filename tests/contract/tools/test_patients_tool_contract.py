import asyncio
from collections.abc import Callable
from datetime import date
from typing import Any, cast

import pytest

from app.graph.tools import patients
from app.schemas.data_agent import (
    ClinicalRecordPayload,
    DataAgentLookupInput,
    DataAgentResult,
    DataAgentStatus,
    PatientPayload,
)


class _ContractPatientService:
    def __init__(self, tracker: Any) -> None:
        self._tracker = tracker

    async def get_patient_history(
        self,
        session: object,
        *,
        name_query: str | None,
        patient_id: int | None,
    ) -> DataAgentResult:
        self._tracker.events.append("service")
        self._tracker.service_calls += 1
        assert session is self._tracker.session
        assert name_query == "Laura"
        assert patient_id == 7
        return DataAgentResult(
            status=DataAgentStatus.SUCCESS,
            lookup=DataAgentLookupInput(name="Laura", patient_id=7),
            patient=PatientPayload(
                id=7,
                full_name="Laura",
                birth_date=date(1988, 5, 17),
                age=37,
                gender="F",
                family_history=False,
                diagnosis="Prediabetes",
                current_medication=None,
            ),
            records=[
                ClinicalRecordPayload(
                    date=date(2025, 3, 10),
                    fasting_glucose=118,
                    post_prandial_glucose=None,
                    hba1c=6.7,
                    weight_kg=70,
                    bmi=25.2,
                    notes=None,
                )
            ],
        )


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

    assert result.startswith("Respuesta del DATA_AGENT")
    assert "Laura" in result
    assert tracker.events == ["factory", "enter", "service", "exit"]
    assert tracker.factory_calls == 1
    assert tracker.enters == 1
    assert tracker.exits == 1
    assert tracker.service_calls == 1
