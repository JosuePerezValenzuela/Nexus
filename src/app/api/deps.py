from app.graph.workflow import get_graph
from app.services.knowledge_service import get_knowledge_service
from app.services.llm_service import get_llm_service
from app.services.naive_service import get_naive_rag_service
from app.services.patient_service import get_patient_service


def get_graph_app():
    return get_graph()


def get_llm_service_dep():
    return get_llm_service()


def get_knowledge_service_dep():
    return get_knowledge_service()


def get_patient_service_dep():
    return get_patient_service()


def get_naive_service_dep():
    return get_naive_rag_service()
