from datetime import date

from app.schemas.data_agent import (
    ClinicalRecordPayload,
    DataAgentLookupInput,
    DataAgentResult,
    DataAgentStatus,
    PatientCandidate,
    PatientPayload,
    render_data_agent_result,
)


def test_render_data_agent_result_success_uses_expected_sections() -> None:
    result = DataAgentResult(
        status=DataAgentStatus.SUCCESS,
        lookup=DataAgentLookupInput(name="Laura"),
        patient=PatientPayload(
            id=7,
            full_name="Laura Gomez",
            birth_date=date(1988, 5, 17),
            age=37,
            gender="F",
            family_history=True,
            diagnosis="DM2",
            current_medication="Metformina",
        ),
        records=[
            ClinicalRecordPayload(
                date=date(2025, 1, 10),
                fasting_glucose=110,
                post_prandial_glucose=150,
                hba1c=6.8,
                weight_kg=70,
                bmi=25.2,
                notes="Control estable",
            ),
            ClinicalRecordPayload(
                date=date(2025, 3, 10),
                fasting_glucose=118,
                post_prandial_glucose=160,
                hba1c=7.1,
                weight_kg=71,
                bmi=25.5,
                notes=None,
            ),
        ],
    )

    rendered = render_data_agent_result(result)

    assert rendered.startswith("Respuesta del DATA_AGENT")
    assert "## Ficha de Identificacion" in rendered
    assert "## Estado Actual" in rendered
    assert "## Analisis Evolutivo" in rendered
    assert "Laura Gomez" in rendered
    assert "Tendencia glucosa ayunas: 110.0 -> 118.0" in rendered


def test_render_data_agent_result_returns_message_for_non_success() -> None:
    result = DataAgentResult(
        status=DataAgentStatus.AMBIGUOUS,
        lookup=DataAgentLookupInput(name="Laura"),
        message="Encontre 2 pacientes con el nombre 'Laura'",
        candidates=[PatientCandidate(id=7, full_name="Laura Gomez", age=37)],
    )

    rendered = render_data_agent_result(result)

    assert "Encontre 2 pacientes con el nombre 'Laura'" in rendered
    assert "ID: 7 | Nombre: Laura Gomez | Edad: 37 anos" in rendered
