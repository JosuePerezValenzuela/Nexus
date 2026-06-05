import logging
from datetime import date, timedelta
from typing import Any

from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.patient import ClinicalRecord, Patient

logger = logging.getLogger(__name__)


def _build_record(today: date, record_data: dict[str, Any]) -> ClinicalRecord:
    return ClinicalRecord(
        date=today - timedelta(days=record_data["days_ago"]),
        fasting_glucose=record_data["fasting_glucose"],
        post_prandial_glucose=record_data.get("post_prandial_glucose"),
        hba1c=record_data.get("hba1c"),
        weight_kg=record_data["weight_kg"],
        height_cm=record_data["height_cm"],
        waist_circumference=record_data.get("waist_circumference"),
        notes=record_data.get("notes"),
    )


def _build_patient(today: date, patient_data: dict[str, Any]) -> Patient:
    patient = Patient(
        full_name=patient_data["full_name"],
        birth_date=patient_data["birth_date"],
        gender=patient_data["gender"],
        family_history=patient_data["family_history"],
        diagnosis=patient_data["diagnosis"],
        current_medication=patient_data["current_medication"],
    )
    patient.records = [
        _build_record(today, record_data) for record_data in patient_data["records"]
    ]
    return patient


def _patient_seed_data() -> list[dict[str, Any]]:
    return [
        {
            "full_name": "Carlos Mamani",
            "birth_date": date(1965, 5, 20),
            "gender": "M",
            "family_history": True,
            "diagnosis": "Diabetes Tipo 2",
            "current_medication": "Metformina 850mg c/12h + Glibenclamida 5mg",
            "records": [
                {
                    "days_ago": 180,
                    "fasting_glucose": 180.0,
                    "post_prandial_glucose": 245.0,
                    "hba1c": 8.2,
                    "weight_kg": 85.0,
                    "height_cm": 165.0,
                    "waist_circumference": 108.0,
                    "notes": "Polidipsia y poliuria marcada.",
                },
                {
                    "days_ago": 90,
                    "fasting_glucose": 172.0,
                    "post_prandial_glucose": 226.0,
                    "hba1c": 7.8,
                    "weight_kg": 84.2,
                    "height_cm": 165.0,
                    "waist_circumference": 106.0,
                    "notes": "Mejora parcial con consejeria, adherencia irregular.",
                },
                {
                    "days_ago": 0,
                    "fasting_glucose": 195.0,
                    "post_prandial_glucose": 262.0,
                    "hba1c": None,
                    "weight_kg": 86.5,
                    "height_cm": 165.0,
                    "waist_circumference": 109.0,
                    "notes": "Paciente no adherente al tratamiento. Riesgo alto.",
                },
            ],
        },
        {
            "full_name": "Elena Choque",
            "birth_date": date(1971, 11, 2),
            "gender": "F",
            "family_history": True,
            "diagnosis": "Diabetes Tipo 2",
            "current_medication": "Metformina 850mg c/12h",
            "records": [
                {
                    "days_ago": 240,
                    "fasting_glucose": 168.0,
                    "post_prandial_glucose": 214.0,
                    "hba1c": 7.9,
                    "weight_kg": 76.0,
                    "height_cm": 158.0,
                    "waist_circumference": 101.0,
                    "notes": "Debut con hiperglucemia persistente y fatiga.",
                },
                {
                    "days_ago": 120,
                    "fasting_glucose": 142.0,
                    "post_prandial_glucose": 189.0,
                    "hba1c": 7.1,
                    "weight_kg": 73.8,
                    "height_cm": 158.0,
                    "waist_circumference": 98.0,
                    "notes": "Adhiere a caminatas y reduce bebidas azucaradas.",
                },
                {
                    "days_ago": 15,
                    "fasting_glucose": 128.0,
                    "post_prandial_glucose": 171.0,
                    "hba1c": 6.8,
                    "weight_kg": 72.4,
                    "height_cm": 158.0,
                    "waist_circumference": 96.0,
                    "notes": "Control en mejoria, mantener plan actual.",
                },
            ],
        },
        {
            "full_name": "Victor Huanca",
            "birth_date": date(1978, 3, 17),
            "gender": "M",
            "family_history": False,
            "diagnosis": "Diabetes Tipo 2",
            "current_medication": "Metformina 1000mg c/12h",
            "records": [
                {
                    "days_ago": 150,
                    "fasting_glucose": 210.0,
                    "post_prandial_glucose": 286.0,
                    "hba1c": 9.1,
                    "weight_kg": 97.0,
                    "height_cm": 172.0,
                    "waist_circumference": 112.0,
                    "notes": "Consulta por vision borrosa y perdida de peso reciente.",
                },
                {
                    "days_ago": 20,
                    "fasting_glucose": 188.0,
                    "post_prandial_glucose": 241.0,
                    "hba1c": 8.4,
                    "weight_kg": 95.8,
                    "height_cm": 172.0,
                    "waist_circumference": 110.0,
                    "notes": "Mejora discreta; persiste mal control glucemico.",
                },
            ],
        },
        {
            "full_name": "Rosa Flores",
            "birth_date": date(1958, 9, 8),
            "gender": "F",
            "family_history": True,
            "diagnosis": "Diabetes Tipo 2",
            "current_medication": "Metformina 850mg c/12h + Insulina basal nocturna",
            "records": [
                {
                    "days_ago": 210,
                    "fasting_glucose": 156.0,
                    "post_prandial_glucose": 203.0,
                    "hba1c": 7.4,
                    "weight_kg": 68.0,
                    "height_cm": 154.0,
                    "waist_circumference": 97.0,
                    "notes": "Control con neuropatia distal leve referida.",
                },
                {
                    "days_ago": 45,
                    "fasting_glucose": 149.0,
                    "post_prandial_glucose": 194.0,
                    "hba1c": 7.2,
                    "weight_kg": 67.4,
                    "height_cm": 154.0,
                    "waist_circumference": 95.0,
                    "notes": "Perfil estable; reforzar autocontrol y cuidado de pies.",
                },
            ],
        },
        {
            "full_name": "Miguel Rojas",
            "birth_date": date(1968, 2, 25),
            "gender": "M",
            "family_history": True,
            "diagnosis": "Diabetes Tipo 2",
            "current_medication": "Metformina 850mg c/12h",
            "records": [
                {
                    "days_ago": 130,
                    "fasting_glucose": 176.0,
                    "post_prandial_glucose": 232.0,
                    "hba1c": 8.0,
                    "weight_kg": 90.0,
                    "height_cm": 169.0,
                    "waist_circumference": 107.0,
                    "notes": "Diagnostico reciente en control ocupacional.",
                },
                {
                    "days_ago": 5,
                    "fasting_glucose": 162.0,
                    "post_prandial_glucose": 214.0,
                    "hba1c": 7.5,
                    "weight_kg": 88.6,
                    "height_cm": 169.0,
                    "waist_circumference": 104.0,
                    "notes": "Respuesta inicial favorable con cambios de habitos.",
                },
            ],
        },
        {
            "full_name": "Juana Quispe",
            "birth_date": date(1980, 8, 15),
            "gender": "F",
            "family_history": True,
            "diagnosis": "Prediabetes",
            "current_medication": None,
            "records": [
                {
                    "days_ago": 120,
                    "fasting_glucose": 119.0,
                    "post_prandial_glucose": 158.0,
                    "hba1c": 6.0,
                    "weight_kg": 79.2,
                    "height_cm": 155.0,
                    "waist_circumference": 99.0,
                    "notes": "Consejeria inicial por aumento de peso y sedentarismo.",
                },
                {
                    "days_ago": 10,
                    "fasting_glucose": 115.0,
                    "post_prandial_glucose": 149.0,
                    "hba1c": 5.9,
                    "weight_kg": 78.0,
                    "height_cm": 155.0,
                    "waist_circumference": 98.0,
                    "notes": "Se indica dieta hipocalorica y ejercicio.",
                },
            ],
        },
        {
            "full_name": "Ana Condori",
            "birth_date": date(1982, 4, 6),
            "gender": "F",
            "family_history": True,
            "diagnosis": "Prediabetes",
            "current_medication": None,
            "records": [
                {
                    "days_ago": 160,
                    "fasting_glucose": 108.0,
                    "post_prandial_glucose": 146.0,
                    "hba1c": 5.7,
                    "weight_kg": 74.0,
                    "height_cm": 160.0,
                    "waist_circumference": 94.0,
                    "notes": "Antecedente de diabetes gestacional referido en anamnesis.",
                },
                {
                    "days_ago": 25,
                    "fasting_glucose": 110.0,
                    "post_prandial_glucose": 150.0,
                    "hba1c": 5.8,
                    "weight_kg": 74.8,
                    "height_cm": 160.0,
                    "waist_circumference": 95.0,
                    "notes": "Persisten colaciones nocturnas y baja actividad fisica.",
                },
            ],
        },
        {
            "full_name": "Pedro Limachi",
            "birth_date": date(1973, 12, 19),
            "gender": "M",
            "family_history": True,
            "diagnosis": "Prediabetes",
            "current_medication": None,
            "records": [
                {
                    "days_ago": 220,
                    "fasting_glucose": 118.0,
                    "post_prandial_glucose": 162.0,
                    "hba1c": 6.0,
                    "weight_kg": 92.0,
                    "height_cm": 170.0,
                    "waist_circumference": 108.0,
                    "notes": "Riesgo alto por obesidad central y turnos nocturnos.",
                },
                {
                    "days_ago": 90,
                    "fasting_glucose": 113.0,
                    "post_prandial_glucose": 151.0,
                    "hba1c": 5.9,
                    "weight_kg": 89.5,
                    "height_cm": 170.0,
                    "waist_circumference": 104.0,
                    "notes": "Disminuye bebidas azucaradas y aumenta caminatas.",
                },
                {
                    "days_ago": 7,
                    "fasting_glucose": 109.0,
                    "post_prandial_glucose": 145.0,
                    "hba1c": 5.7,
                    "weight_kg": 87.8,
                    "height_cm": 170.0,
                    "waist_circumference": 101.0,
                    "notes": "Evolucion favorable sin requerir farmacos.",
                },
            ],
        },
        {
            "full_name": "Lucia Soria",
            "birth_date": date(1989, 6, 30),
            "gender": "F",
            "family_history": False,
            "diagnosis": "Prediabetes",
            "current_medication": None,
            "records": [
                {
                    "days_ago": 140,
                    "fasting_glucose": 104.0,
                    "post_prandial_glucose": 141.0,
                    "hba1c": 5.7,
                    "weight_kg": 68.0,
                    "height_cm": 162.0,
                    "waist_circumference": 88.0,
                    "notes": "Hallazgo en chequeo preventivo anual.",
                },
                {
                    "days_ago": 12,
                    "fasting_glucose": 101.0,
                    "post_prandial_glucose": 136.0,
                    "hba1c": 5.6,
                    "weight_kg": 66.5,
                    "height_cm": 162.0,
                    "waist_circumference": 85.0,
                    "notes": "Buena adherencia a ejercicio aerobico y plan alimentario.",
                },
            ],
        },
        {
            "full_name": "Javier Paredes",
            "birth_date": date(1964, 1, 14),
            "gender": "M",
            "family_history": True,
            "diagnosis": "Prediabetes",
            "current_medication": None,
            "records": [
                {
                    "days_ago": 180,
                    "fasting_glucose": 121.0,
                    "post_prandial_glucose": 166.0,
                    "hba1c": 6.1,
                    "weight_kg": 82.0,
                    "height_cm": 167.0,
                    "waist_circumference": 101.0,
                    "notes": "Prediabetes en contexto de hipertension y vida sedentaria.",
                },
                {
                    "days_ago": 30,
                    "fasting_glucose": 117.0,
                    "post_prandial_glucose": 159.0,
                    "hba1c": 6.0,
                    "weight_kg": 81.0,
                    "height_cm": 167.0,
                    "waist_circumference": 99.0,
                    "notes": "Mejora discreta; requiere sostener actividad fisica.",
                },
            ],
        },
        {
            "full_name": "Roberto Vaca",
            "birth_date": date(1995, 1, 10),
            "gender": "M",
            "family_history": False,
            "diagnosis": "Sano",
            "current_medication": None,
            "records": [
                {
                    "days_ago": 365,
                    "fasting_glucose": 84.0,
                    "post_prandial_glucose": 109.0,
                    "hba1c": 4.9,
                    "weight_kg": 71.0,
                    "height_cm": 175.0,
                    "waist_circumference": 82.0,
                    "notes": "Control anual previo sin hallazgos.",
                },
                {
                    "days_ago": 0,
                    "fasting_glucose": 85.0,
                    "post_prandial_glucose": 111.0,
                    "hba1c": 4.8,
                    "weight_kg": 70.0,
                    "height_cm": 175.0,
                    "waist_circumference": 81.0,
                    "notes": "Control anual normal.",
                },
            ],
        },
        {
            "full_name": "Maria Fernanda Salazar",
            "birth_date": date(1996, 10, 9),
            "gender": "F",
            "family_history": False,
            "diagnosis": "Sano",
            "current_medication": None,
            "records": [
                {
                    "days_ago": 200,
                    "fasting_glucose": 87.0,
                    "post_prandial_glucose": 114.0,
                    "hba1c": 4.9,
                    "weight_kg": 60.5,
                    "height_cm": 164.0,
                    "waist_circumference": 74.0,
                    "notes": "Chequeo preventivo con parametros normales.",
                },
                {
                    "days_ago": 14,
                    "fasting_glucose": 84.0,
                    "post_prandial_glucose": 110.0,
                    "hba1c": 4.8,
                    "weight_kg": 60.0,
                    "height_cm": 164.0,
                    "waist_circumference": 73.0,
                    "notes": "Mantiene actividad fisica regular y dieta balanceada.",
                },
            ],
        },
        {
            "full_name": "Diego Colque",
            "birth_date": date(1984, 7, 21),
            "gender": "M",
            "family_history": False,
            "diagnosis": "Sano",
            "current_medication": None,
            "records": [
                {
                    "days_ago": 190,
                    "fasting_glucose": 90.0,
                    "post_prandial_glucose": 118.0,
                    "hba1c": 5.1,
                    "weight_kg": 77.0,
                    "height_cm": 178.0,
                    "waist_circumference": 86.0,
                    "notes": "Control ocupacional sin alteraciones.",
                },
                {
                    "days_ago": 18,
                    "fasting_glucose": 88.0,
                    "post_prandial_glucose": 116.0,
                    "hba1c": 5.0,
                    "weight_kg": 76.4,
                    "height_cm": 178.0,
                    "waist_circumference": 85.0,
                    "notes": "Parametria estable; se refuerza control anual.",
                },
            ],
        },
        {
            "full_name": "Sofia Caceres",
            "birth_date": date(1992, 2, 12),
            "gender": "F",
            "family_history": False,
            "diagnosis": "Sano",
            "current_medication": None,
            "records": [
                {
                    "days_ago": 3,
                    "fasting_glucose": 82.0,
                    "post_prandial_glucose": 107.0,
                    "hba1c": 4.7,
                    "weight_kg": 58.0,
                    "height_cm": 168.0,
                    "waist_circumference": 71.0,
                    "notes": "Evaluacion de bienestar general sin factores de riesgo.",
                },
            ],
        },
        {
            "full_name": "Luis Torres",
            "birth_date": date(1976, 5, 4),
            "gender": "M",
            "family_history": True,
            "diagnosis": "Sano",
            "current_medication": None,
            "records": [
                {
                    "days_ago": 260,
                    "fasting_glucose": 92.0,
                    "post_prandial_glucose": 121.0,
                    "hba1c": 5.2,
                    "weight_kg": 79.0,
                    "height_cm": 173.0,
                    "waist_circumference": 89.0,
                    "notes": "Control por antecedente familiar; sin alteraciones.",
                },
                {
                    "days_ago": 120,
                    "fasting_glucose": 89.0,
                    "post_prandial_glucose": 118.0,
                    "hba1c": 5.0,
                    "weight_kg": 77.8,
                    "height_cm": 173.0,
                    "waist_circumference": 87.0,
                    "notes": "Mejora de habitos y descenso ponderal leve.",
                },
                {
                    "days_ago": 9,
                    "fasting_glucose": 91.0,
                    "post_prandial_glucose": 119.0,
                    "hba1c": 5.1,
                    "weight_kg": 78.1,
                    "height_cm": 173.0,
                    "waist_circumference": 87.0,
                    "notes": "Perfil metabolico conservado; continuar seguimiento anual.",
                },
            ],
        },
    ]


async def init_db(session: AsyncSession) -> None:
    """
    Funcion idempotente para sembrar datos iniciales.
    Si ya existen pacientes, no hacemos nada.
    """
    patients = await session.exec(select(Patient).limit(1))
    patient = patients.first()
    if patient:
        logger.info("La base de datos ya tiene pacientes, seeder omitido.")
        return

    logger.info("Sembrando cohorte mock de pacientes para demo clinica...")

    today = date.today()
    seeded_patients = [
        _build_patient(today, patient_data) for patient_data in _patient_seed_data()
    ]

    session.add_all(seeded_patients)
    await session.commit()

    logger.info("Seeding completado exitosamente con %s pacientes.", len(seeded_patients))
