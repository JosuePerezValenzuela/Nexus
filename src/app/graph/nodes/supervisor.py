from typing import Any, Literal, cast

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from pydantic import BaseModel, Field

from app.graph.prompt import SUPERVISOR_PROMPT
from app.graph.state import AgentState, merge_trace
from app.services.llm_service import get_llm_service

# Definimos las opciones de ruteo (El "menu" del supervisor)
# FINISH: Cuando ya tiene la respuesta final para el usuario

options = ["DOCS_AGENT", "DATA_AGENT", "FINISH"]


# Schema de Salida (Obligamos al LLM a elegir una de las opciones)
class RouteResponse(BaseModel):
    next: Literal["DOCS_AGENT", "DATA_AGENT", "FINISH"] = Field(
        description="El sigueinte nodo/agente al se debe llamar"
    )


# Prompt del supervisor
SYSTEM_PROMPT = SUPERVISOR_PROMPT

prompt = ChatPromptTemplate.from_messages(  # type: ignore
    [
        ("system", SYSTEM_PROMPT),
        MessagesPlaceholder(variable_name="messages"),
        (
            "system",
            "Dada la conversacion anterior, ¿quien deberia actuar ahora? "
            "O deberiamos terminar (FINISH)? Selecciona uno: {options}",
        ),
    ]
).partial(options=str(options))


# El nodo supervisor
async def supervisor_node(state: AgentState) -> dict[str, Any]:
    supervisor_chain = prompt | get_llm_service().llm.with_structured_output(  # type: ignore
        RouteResponse, method="json_mode"
    )

    try:
        result = await supervisor_chain.ainvoke(state)  # type: ignore

        # Si el parsing falla, terminamos
        if not result or not result.next:  # type: ignore
            return {
                "next": "FINISH",
                "trace": merge_trace(
                    state,
                    workflow_entry={"node": "supervisor", "decision": "FINISH"},
                ),
            }

        next_node = cast(Literal["DOCS_AGENT", "DATA_AGENT", "FINISH"], result.next)
        return {
            "next": next_node,
            "trace": merge_trace(
                state,
                workflow_entry={"node": "supervisor", "decision": next_node},
            ),
        }

    except Exception as e:
        # Si el llm alucina, terminamos para evitar bucles
        print(f"Error en supervisor: {e}")
        return {
            "next": "FINISH",
            "trace": merge_trace(
                state,
                workflow_entry={"node": "supervisor", "decision": "FINISH"},
            ),
        }
