from datetime import date
from typing import Any

from sqlalchemy.orm import selectinload
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.patient import Patient
from app.schemas.data_agent import (
    ClinicalRecordPayload,
    DataAgentLookupInput,
    DataAgentResult,
    DataAgentStatus,
    PatientCandidate,
    PatientPayload,
)


class PatientService:
    async def get_patient_history(
        self,
        session: AsyncSession,
        name_query: str | None = None,
        patient_id: int | None = None,
    ) -> DataAgentResult:
        normalized_name = self._normalize_name_query(name_query)
        lookup = DataAgentLookupInput(name=normalized_name, patient_id=patient_id)

        if patient_id:
            statement = (
                select(Patient)
                .where(Patient.id == patient_id)
                .options(selectinload(Patient.records))  # type: ignore
            )
            result = await session.exec(statement)
            patient = result.first()

            if not patient and normalized_name is None:
                return DataAgentResult(
                    status=DataAgentStatus.NOT_FOUND,
                    lookup=lookup,
                    message=f"Error: No existe ningun paciente con el ID {patient_id}",
                )

            if patient:
                return self._build_result(patient, lookup)

        if normalized_name:
            statement = (
                select(Patient)
                .where(col(Patient.full_name).ilike(f"%{normalized_name}%"))
                .options(selectinload(Patient.records))  # type: ignore
            )

            result = await session.exec(statement)
            results = result.all()

            if not results:
                return DataAgentResult(
                    status=DataAgentStatus.NOT_FOUND,
                    lookup=lookup,
                    message=(
                        f"No se encontro ningun paciente con el nombre '{normalized_name}'."
                    ),
                )

            if len(results) > 1:
                return DataAgentResult(
                    status=DataAgentStatus.AMBIGUOUS,
                    lookup=lookup,
                    message=(
                        f"Encontre {len(results)} pacientes con el nombre '{normalized_name}' "
                        "Por favor, se mas especifico (menciona el ID):"
                    ),
                    candidates=[
                        PatientCandidate(
                            id=patient.id,
                            full_name=patient.full_name,
                            age=self._calculate_age(patient.birth_date),
                        )
                        for patient in results
                        if patient.id is not None
                    ],
                )

            patient = results[0]
            return self._build_result(patient, lookup)

        return DataAgentResult(
            status=DataAgentStatus.INVALID_QUERY,
            lookup=lookup,
            message="Debes proporcionar un nombre o un ID para buscar.",
        )

    def _build_result(
        self,
        patient: Patient,
        lookup: DataAgentLookupInput,
    ) -> DataAgentResult:
        age = self._calculate_age(patient.birth_date)
        records = sorted(patient.records, key=lambda record: record.date)

        return DataAgentResult(
            status=DataAgentStatus.SUCCESS,
            lookup=lookup,
            patient=PatientPayload(
                id=self._require_patient_id(patient),
                full_name=patient.full_name,
                birth_date=patient.birth_date,
                age=age,
                gender=patient.gender,
                family_history=patient.family_history,
                diagnosis=patient.diagnosis,
                current_medication=patient.current_medication,
            ),
            records=[
                ClinicalRecordPayload(
                    date=record.date,
                    fasting_glucose=record.fasting_glucose,
                    post_prandial_glucose=record.post_prandial_glucose,
                    hba1c=record.hba1c,
                    weight_kg=record.weight_kg,
                    bmi=record.bmi,
                    notes=record.notes,
                )
                for record in records
            ],
        )

    def _normalize_name_query(self, name_query: str | None) -> str | None:
        if name_query is None:
            return None

        normalized_name = name_query.strip()
        return normalized_name or None

    def _require_patient_id(self, patient: Patient) -> int:
        if patient.id is None:
            raise ValueError("Patient must have a persisted id before building payload.")

        return patient.id

    def _calculate_age(self, born: date) -> int:
        today = date.today()
        return (
            today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        )  # noqa: E501

_patient_service_cache: PatientService | None = None


def get_patient_service() -> PatientService:
    global _patient_service_cache

    if _patient_service_cache is None:
        _patient_service_cache = PatientService()

    return _patient_service_cache


def reset_patient_service_cache() -> None:
    global _patient_service_cache
    _patient_service_cache = None


class _PatientServiceShim:
    """Compatibility shim for legacy imports during seam migration."""

    def __getattr__(self, name: str) -> Any:
        return getattr(get_patient_service(), name)


patient_service = _PatientServiceShim()
