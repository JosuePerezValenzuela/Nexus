from typing import Any, cast

from langchain_core.prompts import ChatPromptTemplate
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.knowledge import KnowledgeBase
from app.schemas.data_agent import (
    ClinicalRecordPayload,
    DataAgentLookupInput,
    DataAgentResult,
    DataAgentStatus,
)
from app.services.knowledge_service import get_knowledge_service
from app.services.llm_service import get_llm_service
from app.services.patient_service import get_patient_service

LOOKUP_EXTRACTION_PROMPT = (
    "Eres el extractor estructurado del baseline naive de Nexus Health.\n"
    "Extrae un objeto JSON valido para DataAgentLookupInput a partir de la consulta.\n"
    "Reglas:\n"
    "- Usa patient_id solo si el usuario menciona un ID explicito.\n"
    "- Usa name solo si el usuario menciona un nombre identificable del paciente.\n"
    "- No inventes valores.\n"
    "- Si la consulta no incluye un paciente claro, devuelve null en ambos campos."
)

FINAL_ANSWER_PROMPT = (
    "Eres el baseline monoagente de Nexus Health para un experimento controlado.\n"
    "Responde solo con el contexto provisto en esta conversacion.\n"
    "No inventes datos, no completes huecos con conocimiento externo y no asumas hechos no mencionados.\n\n"
    "Reglas de respuesta:\n"
    "1. Distingue claramente entre hechos del paciente y contexto documental general.\n"
    "2. Trata el contexto del paciente como hechos puntuales del caso; no lo mezcles con recomendaciones generales.\n"
    "3. Trata el contexto documental como informacion general; "
    "no lo presentes como si fuera un hecho confirmado del paciente.\n"
    "4. Si solo hay contexto de paciente, responde solo con ese contexto.\n"
    "5. Si solo hay contexto documental, responde solo con ese contexto.\n"
    "6. Si hay ambos tipos de contexto, integra ambos de forma clara y separada cuando haga falta.\n"
    "7. Si la informacion no alcanza para responder, admitelo explicitamente.\n"
    "8. No cites fuentes no provistas ni hagas recomendaciones categoricas sin respaldo en el contexto.\n\n"
    "Formato esperado:\n"
    "- Respuesta breve, directa y estable.\n"
    "- Cuando corresponda, separa 'Datos del paciente' de 'Contexto documental'.\n"
    "- Si no hay base suficiente para una conclusion, dilo de forma explicita."
)

lookup_prompt = ChatPromptTemplate.from_messages(  # type: ignore
    [
        ("system", LOOKUP_EXTRACTION_PROMPT),
        ("user", "{query}"),
        ("system", "Devuelve solo el objeto JSON solicitado."),
    ]
)


class NaiveRAGService:
    def __init__(self) -> None:
        self._llm_service_getter = get_llm_service
        self._knowledge_service_getter = get_knowledge_service
        self._patient_service_getter = get_patient_service

    async def answer_question(self, session: AsyncSession, query: str) -> dict[str, Any]:
        llm_service = self._llm_service_getter()
        lookup = await self._extract_patient_lookup(query)
        patient_result = await self._get_patient_result(session, lookup)
        patient_context = self._build_patient_context(patient_result)
        patient_summary = self._build_patient_summary(patient_result)

        retrieved_chunks = await self._search_documents(
            session,
            query,
            context_summary=patient_summary,
        )
        document_context = self._build_document_context(retrieved_chunks)
        sources = self._build_sources(patient_result, retrieved_chunks)

        if not patient_context and not document_context:
            return {
                "answer": "No encontre informacion relevante en la base de conocimiento",  # noqa: E501
                "sources": sources,
            }

        system_prompt = (
            f"{FINAL_ANSWER_PROMPT}\n\n"
            f"--- CONTEXTO PACIENTE ---\n{patient_context or 'Sin contexto de paciente.'}\n\n"
            f"--- CONTEXTO DOCUMENTAL ---\n{document_context or 'Sin contexto documental.'}\n"
        )

        response = await llm_service.llm.ainvoke([("system", system_prompt), ("user", query)])

        answer_text = cast(str, response.content)  # type: ignore

        return {
            "answer": answer_text,
            "sources": sources,
        }

    async def _extract_patient_lookup(self, query: str) -> DataAgentLookupInput:
        llm_service = self._llm_service_getter()
        extraction_chain = lookup_prompt | llm_service.llm.with_structured_output(  # type: ignore
            DataAgentLookupInput,
            method="json_mode",
        )

        try:
            return cast(
                DataAgentLookupInput,
                await extraction_chain.ainvoke({"query": query}),  # type: ignore[arg-type]
            )
        except Exception:
            return DataAgentLookupInput()

    async def _get_patient_result(
        self,
        session: AsyncSession,
        lookup: DataAgentLookupInput,
    ) -> DataAgentResult | None:
        if lookup.patient_id is None and not lookup.name:
            return None

        patient_service = self._patient_service_getter()
        return await patient_service.get_patient_history(
            session,
            name_query=lookup.name,
            patient_id=lookup.patient_id,
        )

    async def _search_documents(
        self,
        session: AsyncSession,
        query: str,
        context_summary: str | None,
    ) -> list[KnowledgeBase]:
        knowledge_service = self._knowledge_service_getter()
        return await knowledge_service.search_similarity(
            session,
            query,
            context_summary=context_summary,
        )

    def _build_patient_summary(self, result: DataAgentResult | None) -> str | None:
        if result is None or result.status is not DataAgentStatus.SUCCESS:
            return None

        patient = result.patient
        if patient is None:
            return None

        latest_record = result.records[-1] if result.records else None
        lines = [
            f"Paciente {patient.full_name} (ID {patient.id})",
            f"Edad: {patient.age} anos",
            f"Sexo: {patient.gender}",
            f"Diagnostico: {patient.diagnosis}",
            ("Antecedentes familiares: si" if patient.family_history else "Antecedentes familiares: no"),
            f"Medicacion actual: {patient.current_medication or 'ninguna reportada'}",
        ]

        if latest_record is not None:
            lines.extend(
                [
                    f"Ultimo control: {latest_record.date}",
                    f"Glucosa en ayunas: {latest_record.fasting_glucose} mg/dL",
                    f"HbA1c: {latest_record.hba1c if latest_record.hba1c is not None else 'no reportada'}",
                ]
            )

        return "; ".join(lines)

    def _build_patient_context(self, result: DataAgentResult | None) -> str:
        if result is None:
            return ""

        if result.status is DataAgentStatus.SUCCESS and result.patient is not None:
            summary = self._build_patient_summary(result)
            record_lines = [self._format_record(record) for record in result.records[-3:]]
            context_parts = [summary or ""]
            if record_lines:
                context_parts.append("Controles recientes:\n" + "\n".join(record_lines))
            return "\n\n".join(part for part in context_parts if part)

        if result.status is DataAgentStatus.AMBIGUOUS:
            candidate_lines = [
                f"- ID {candidate.id}: {candidate.full_name}, {candidate.age} anos" for candidate in result.candidates
            ]
            candidates_text = "\n".join(candidate_lines)
            return f"No se identifico un paciente unico. {result.message or ''}\n{candidates_text}".strip()

        return result.message or ""

    def _build_document_context(self, chunks: list[KnowledgeBase]) -> str:
        entries: list[str] = []
        for chunk in chunks:
            entries.append(
                "\n".join(
                    [
                        f"Fuente: {chunk.source or 'desconocida'}",
                        f"Titulo: {chunk.title}",
                        f"Contenido: {chunk.content}",
                    ]
                )
            )
        return "\n\n".join(entries)

    def _build_sources(
        self,
        patient_result: DataAgentResult | None,
        chunks: list[KnowledgeBase],
    ) -> list[dict[str, str]]:
        sources: list[dict[str, str]] = []

        if (
            patient_result is not None
            and patient_result.status is DataAgentStatus.SUCCESS
            and patient_result.patient is not None
        ):
            sources.append(
                {
                    "type": "patient",
                    "label": patient_result.patient.full_name,
                    "detail": (f"ID {patient_result.patient.id} | {len(patient_result.records)} registros clinicos"),
                }
            )

        seen_documents: set[tuple[str, str]] = set()
        for chunk in chunks:
            document_key = (chunk.source or "desconocida", chunk.title)
            if document_key in seen_documents:
                continue
            seen_documents.add(document_key)
            sources.append(
                {
                    "type": "document",
                    "label": chunk.title,
                    "detail": chunk.source or "desconocida",
                }
            )

        return sources

    def _format_record(self, record: ClinicalRecordPayload) -> str:
        return (
            f"- {record.date}: glucosa ayunas {record.fasting_glucose} mg/dL, "
            f"HbA1c {record.hba1c if record.hba1c is not None else 'no reportada'}, "
            f"peso {record.weight_kg} kg, IMC {record.bmi}"
        )


_naive_service_cache: NaiveRAGService | None = None


def get_naive_rag_service() -> NaiveRAGService:
    global _naive_service_cache

    if _naive_service_cache is None:
        _naive_service_cache = NaiveRAGService()

    return _naive_service_cache


def reset_naive_rag_service_cache() -> None:
    global _naive_service_cache
    _naive_service_cache = None


naiveRAGService = get_naive_rag_service()
