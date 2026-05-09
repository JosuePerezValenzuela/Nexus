from langchain_core.tools import tool  # type: ignore

from app.core.session import get_session_factory
from app.schemas.data_agent import DataAgentLookupInput, render_data_agent_result
from app.services.patient_service import get_patient_service


@tool(args_schema=DataAgentLookupInput)
async def lookup_patient_history(
    name: str | None = None, patient_id: int | None = None
) -> str:  # noqa: E501
    """
    Busca el historial clinico de un paciente.
    - Si tienes el ID, usalo por encima del nombre (es mas preciso).
    - Si no, busca por nombre.
    """
    session_factory = get_session_factory()
    patient_service = get_patient_service()

    async with session_factory() as session:
        result = await patient_service.get_patient_history(
            session, name_query=name, patient_id=patient_id
        )
        return render_data_agent_result(result)
