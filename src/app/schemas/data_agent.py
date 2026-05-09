from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field


class DataAgentStatus(StrEnum):
    SUCCESS = "success"
    NOT_FOUND = "not_found"
    AMBIGUOUS = "ambiguous"
    INVALID_QUERY = "invalid_query"


def _default_candidates() -> list["PatientCandidate"]:
    return []


def _default_records() -> list["ClinicalRecordPayload"]:
    return []


class DataAgentLookupInput(BaseModel):
    name: str | None = Field(default=None, description="Nombre del paciente")
    patient_id: int | None = Field(default=None, description="ID unico del paciente")


class PatientCandidate(BaseModel):
    id: int
    full_name: str
    age: int


class PatientPayload(BaseModel):
    id: int
    full_name: str
    birth_date: date
    age: int
    gender: str
    family_history: bool
    diagnosis: str
    current_medication: str | None = None


class ClinicalRecordPayload(BaseModel):
    date: date
    fasting_glucose: float
    post_prandial_glucose: float | None = None
    hba1c: float | None = None
    weight_kg: float
    bmi: float
    notes: str | None = None


class DataAgentResult(BaseModel):
    status: DataAgentStatus
    lookup: DataAgentLookupInput
    message: str | None = None
    patient: PatientPayload | None = None
    records: list[ClinicalRecordPayload] = Field(default_factory=_default_records)
    candidates: list[PatientCandidate] = Field(default_factory=_default_candidates)


def render_data_agent_result(result: DataAgentResult) -> str:
    if result.status is not DataAgentStatus.SUCCESS or result.patient is None:
        lines = [result.message or "No se encontro ningun paciente con los datos proporcionados."]
        if result.candidates:
            for candidate in result.candidates:
                lines.append(f"- ID: {candidate.id} | Nombre: {candidate.full_name} | Edad: {candidate.age} anos")
        return "\n".join(lines)

    patient = result.patient
    records = result.records
    lines = [
        "Respuesta del DATA_AGENT",
        "",
        "## Ficha de Identificacion",
        f"- ID: {patient.id}",
        f"- Nombre: {patient.full_name}",
        f"- Edad: {patient.age} anos ({patient.birth_date})",
        f"- Sexo: {patient.gender}",
        f"- Antecedentes familiares: {_render_family_history(patient.family_history)}",
        f"- Medicacion actual: {patient.current_medication or 'Ninguna reportada'}",
        "",
        "## Estado Actual",
        f"- Diagnostico base: {patient.diagnosis}",
    ]

    latest_record = records[-1] if records else None
    if latest_record is None:
        lines.append("- Sin registros clinicos previos")
    else:
        lines.extend(
            [
                f"- Fecha del ultimo registro: {latest_record.date}",
                f"- Glucosa ayunas: {latest_record.fasting_glucose} mg/dL",
                (f"- Glucosa post-prandial: {_render_optional_value(latest_record.post_prandial_glucose, 'mg/dL')}"),
                f"- HbA1c: {_render_hba1c(latest_record.hba1c)}",
                f"- Peso: {latest_record.weight_kg} kg",
                f"- IMC: {latest_record.bmi}",
                f"- Nota medica: {latest_record.notes or 'Sin observaciones'}",
            ]
        )

    lines.extend(["", "## Analisis Evolutivo"])
    if records:
        lines.extend(_render_trends(records))
        lines.extend(["", "## Historial Clinico"])
        for record in records:
            lines.extend(
                [
                    f"- Fecha: {record.date}",
                    f"  - Glucosa ayunas: {record.fasting_glucose} mg/dL",
                    (f"  - Glucosa post-prandial: {_render_optional_value(record.post_prandial_glucose, 'mg/dL')}"),
                    f"  - HbA1c: {_render_hba1c(record.hba1c)}",
                    f"  - Peso: {record.weight_kg} kg",
                    f"  - IMC: {record.bmi}",
                    f"  - Nota medica: {record.notes or 'Sin observaciones'}",
                ]
            )
    else:
        lines.append("- Sin datos suficientes para analizar evolucion")

    return "\n".join(lines)


def _render_family_history(value: bool) -> str:
    return "Si" if value else "No"


def _render_optional_value(value: float | None, unit: str) -> str:
    if value is None:
        return "No reportada"
    return f"{value} {unit}"


def _render_hba1c(value: float | None) -> str:
    if value is None:
        return "No reportada"
    control = "Controlado" if value < 7.0 else "Fuera de meta"
    return f"{value}% ({control})"


def _render_trends(records: list[ClinicalRecordPayload]) -> list[str]:
    recent_records = records[-3:]
    fasting_trend = " -> ".join(str(record.fasting_glucose) for record in recent_records)
    weight_trend = " -> ".join(str(record.weight_kg) for record in recent_records)
    lines = [
        f"- Ultimos {len(recent_records)} registros revisados",
        f"- Tendencia glucosa ayunas: {fasting_trend}",
        f"- Tendencia peso: {weight_trend}",
    ]
    hba1c_values = [str(record.hba1c) for record in recent_records if record.hba1c is not None]
    if hba1c_values:
        lines.append(f"- Tendencia HbA1c: {' -> '.join(hba1c_values)}")
    return lines
