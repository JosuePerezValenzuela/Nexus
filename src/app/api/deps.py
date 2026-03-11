from app.graph.workflow import graph
from app.services.knowledge_service import get_knowledge_service
from app.services.llm_service import get_llm_service
from app.services.patient_service import get_patient_service


def get_graph_app():
    # Keep this adapter thin so endpoints can override dependencies in tests.
    return graph


def get_llm_service_dep():
    return get_llm_service()


def get_knowledge_service_dep():
    return get_knowledge_service()


def get_patient_service_dep():
    return get_patient_service()
