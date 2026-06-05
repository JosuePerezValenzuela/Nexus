# AGENTS.md - Guia de Desarrollo del Repositorio Nexus

## 1) Proposito del repositorio
Este repo implementa un sistema clinico multiagente con:
- Backend API en FastAPI.
- Orquestacion de agentes con LangGraph.
- RAG con PostgreSQL + pgvector.
- Frontend demo en Streamlit.

Objetivo principal: respuestas clinicas asistidas por datos de pacientes y literatura medica, con trazabilidad operativa minima y bajo riesgo de alucinacion.

## 2) Stack y herramientas oficiales
- Python 3.12.
- Gestor de dependencias/entorno: `uv`.
- Backend: FastAPI, SQLModel, psycopg/asyncpg, slowapi.
- IA: LangChain, LangGraph, endpoint compatible con OpenAI, embeddings HF.
- DB: PostgreSQL + extension `vector`.
- Frontend: Streamlit.
- Lint/format: Ruff.
- Type checking: Pyright.
- Tests: Pytest.
- Infra local obligatoria: Docker Compose.

Regla: no introducir nuevas herramientas base (ORM, framework web, task runner) sin RFC corto en PR.

## 3) Mapa del proyecto y limites arquitectonicos
Mapa rapido del repo:

```text
.
|- src/app/
|  |- main.py                # FastAPI app, lifespan, docs, startup DB
|  |- api/                   # HTTP layer, deps, routers v1
|  |- core/                  # settings, observability, limiter, DB session
|  |- db/                    # bootstrap y seed de datos mock
|  |- graph/
|  |  |- workflow.py         # grafo principal y wiring de nodos
|  |  |- state.py            # estado compartido, trace/evidence/artifacts
|  |  |- prompt.py           # prompts base del sistema y specialist
|  |  |- nodes/              # supervisor, DATA_AGENT, specialist, safety gate
|  |  `- tools/              # RAG y tools legacy/usadas por agentes ReAct
|  |- models/                # modelos SQLModel de pacientes y conocimiento
|  |- schemas/               # contratos API y DTOs del graph/data agent
|  `- services/              # logica de negocio reusable (LLM, paciente, safety)
|- frontend/
|  |- app.py                 # cliente Streamlit
|  `- AGENTS.md              # reglas especificas del frontend
|- tests/
|  |- api/                   # tests HTTP/API
|  |- contract/              # contratos del graph y tools
|  `- conftest.py            # fixtures compartidas
|- docs/                     # runbooks, safety gate, screenshots
|- openspec/                 # cambios/specs SDD del repo
|- .devcontainer/            # Dockerfile del backend/devcontainer
|- docker-compose.yml        # backend + db para desarrollo local
|- pyproject.toml            # deps, ruff, pytest, script dev
`- AGENTS.md                 # reglas globales del repo
```

Regla de oro: evitar mezclar responsabilidades entre capas.

Limites por carpeta:
- `src/app/api/`: HTTP puro (request/response, status codes, validacion, serializacion).
- `src/app/services/`: logica de negocio, acceso reusable y sin detalles HTTP.
- `src/app/graph/`: orquestacion, prompts, estado, nodos y tools de agentes.
- `src/app/models/`: persistencia SQLModel.
- `src/app/schemas/`: contratos publicos y estructuras tipadas del graph.
- `src/app/core/`: configuracion, DB session, observabilidad y concerns transversales.
- `src/app/db/`: inicializacion/seeding.
- `frontend/`: cliente demo y consumo API.

## 4) Arquitectura actual del sistema
La arquitectura real hoy no es el diagrama viejo de "todos son ReAct". El estado actual es este:

### Backend FastAPI
- `src/app/main.py` crea la app, registra CORS, rate limiting y docs no productivas.
- El lifespan corre `create_db_and_tables()` al startup; ahi tambien se engancha el bootstrap de DB.
- El endpoint principal es `src/app/api/v1/endpoints/agent.py`, que invoca el graph y expone `response`, `trace`, `evidence` y `safety` cuando aplica.

### Workflow LangGraph
- El grafo principal vive en `src/app/graph/workflow.py`.
- Flujo actual: `supervisor -> DATA_AGENT|DOCS_AGENT -> supervisor -> specialist -> safety_gate`.
- `specialist` sigue siendo el sintetizador final y `safety_gate` es el ultimo filtro antes de responder.

### DATA_AGENT refactorizado
- `DATA_AGENT` ya NO usa ReAct.
- Ahora es un nodo directo (`src/app/graph/nodes/data_agent.py`) con extraccion estructurada a `DataAgentLookupInput`, llamada directa a `patient_service`, y salida tipada.
- Produce trazabilidad minima util en `state.trace`, `state.artifacts` y `state.evidence`.
- La evidencia minima actual incluye `status`, `summary`, `lookup`, `patient_id`, `patient_name`, `record_count` y `candidate_count`.

### DOCS_AGENT actual
- `DOCS_AGENT` sigue siendo un agente ReAct creado en `src/app/graph/workflow.py` con la tool `search_knowledge_base`.
- Hoy resuelve consultas de literatura/guia, pero no deja una estructura de evidencia/artifacts equivalente a la del `DATA_AGENT`.

### Supervisor, specialist y safety gate
- El `supervisor` (`src/app/graph/nodes/supervisor.py`) ya enruta usando mezcla de texto del usuario, `trace`, `messages`, `evidence` y `decision_reason`.
- No depende solo del ultimo string libre: ya entiende estados como `patient_context_ready`, `medical_research_requested`, `data_ambiguous`, etc.
- OJO: todavia hay heuristicas fragiles por keywords y algunos chequeos por prefijos de mensajes (`"Respuesta del DATA_AGENT"`, `"Respuesta del DOCS_AGENT"`).
- `specialist` sigue siendo simple: toma historial completo y sintetiza con prompt final. Aun no consume artifacts estructurados de forma nativa.
- `safety_gate` puede reescribir o escalar la respuesta final si `SAFETY_GATE_ENABLED=true`.

### Datos mock / seed actual
- El seed de pacientes vive en `src/app/db/init_data.py`.
- Hoy la cohorte mock ampliada es de 15 pacientes.
- El seed es idempotente: si ya existe al menos un paciente, se omite por completo.

## 5) Entorno y comandos de trabajo
Regla operativa REAL: `uv`, `ruff`, `pytest`, `pyright` y cualquier comando de codigo se corren DENTRO del contenedor `backend`, no en el host.

Flujo base:
- Levantar entorno: `docker compose up -d`
- Instalar/sincronizar deps dentro del contenedor: `docker compose exec backend uv sync`
- Backend dev: `docker compose exec backend uv run dev`
- Frontend demo: `docker compose exec backend uv run streamlit run frontend/app.py`

Calidad minima antes de PR:
- `docker compose exec backend uv run ruff check .`
- `docker compose exec backend uv run ruff format --check .`
- `docker compose exec backend uv run pyright`
- Si agregas o cambias comportamiento: `docker compose exec backend uv run pytest`

Notas operativas importantes:
- En `docker-compose.yml` el servicio `backend` arranca con `sleep infinity`; no "levanta solo" la app.
- El codigo del repo se monta en `/workspaces/Nexus` dentro del contenedor.
- El `.venv` se aisla en un volumen del contenedor; no asumas que el host refleja el entorno real.

## 6) Estado actual relevante y cambios recientes
- `DATA_AGENT` ya no usa ReAct; ahora hace extraccion estructurada + service call directa.
- El graph ya devuelve trazabilidad minima util: `trace`, `evidence` y `artifacts` para el camino de datos.
- El `supervisor` ya enruta usando `evidence/trace/messages` y persiste `decision_reason`.
- El endpoint `/api/v1/agent/chat` ya puede exponer `trace` y `evidence` en la respuesta.
- El seed de pacientes mock fue ampliado a 15 casos.
- Hay tests de contrato/API para supervisor, specialist, tools y safety gate.
- Ya existe CI en `.github/workflows/ci.yml`; el AGENTS viejo que decia "sin CI" quedo desactualizado.

## 7) Convenciones de codigo
### Python
- Seguir Ruff (`E,F,I,B,UP`).
- Usar type hints en APIs publicas de modulos.
- Evitar funciones con multiples responsabilidades.
- Evitar `except Exception` sin contexto y sin logging util.

### FastAPI
- Endpoints livianos: parseo, validacion, delegacion a services.
- Errores con `HTTPException` consistente y mensajes accionables.
- No meter logica de negocio en routers.

### Services
- Manejar transacciones de forma explicita.
- Mantener metodos pequenos, testeables y deterministas cuando aplique.
- No acoplar services a detalles de UI/frontend.

### Graph/Agents
- Cambios en prompts o reglas de ruteo requieren justificar impacto.
- Mantener guardrails anti-alucinacion.
- Si agregas trazabilidad nueva, preferi `evidence/artifacts/trace` antes que strings ad hoc en mensajes.
- Evitar agregar tools sin evaluar seguridad, costo y observabilidad.

## 8) Datos, seguridad y compliance
- Nunca hardcodear secretos, tokens o credenciales.
- Nunca commitear `.env`, dumps de BD ni archivos con datos sensibles.
- Usar datos sinteticos para desarrollo y demos.
- No loggear informacion sensible del paciente en texto plano.
- Validar tamano/tipo de archivos subidos antes de procesarlos.

## 9) Politica de cambios
- Cambios pequenos y enfocados por PR.
- Commits en formato Conventional Commits (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `chore:`).
- Si se modifica contrato API, actualizar doc y cliente en el mismo PR.
- Si se modifica modelo de datos, documentar estrategia de migracion/backfill.

## 10) Checklist minimo antes de merge
- [ ] Ruff check/format en verde dentro del contenedor.
- [ ] `docker compose exec backend uv run pyright` sin errores.
- [ ] Sin secretos en diff.
- [ ] Logs y manejo de errores razonables.
- [ ] Contratos API consistentes (schemas + endpoints).
- [ ] Si hubo cambios en graph/prompts, validar al menos 3 escenarios:
  1) pregunta general,
  2) consulta de paciente,
  3) consulta de paciente + guias.

## 11) Riesgos y gotchas importantes
- `DOCS_AGENT` y `specialist` siguen dependiendo demasiado de texto libre; la ruta de docs todavia no tiene evidencia estructurada pareja a la de datos.
- El `supervisor` mejoro, pero aun tiene heuristicas por keywords y prefijos de mensajes; cambios de wording pueden romper routing.
- El seed de pacientes es "todo o nada": si ya hay un paciente, no agrega los faltantes.
- La inicializacion/creacion de tablas sigue acoplada al startup de FastAPI.
- El graph se cachea globalmente en `src/app/graph/workflow.py`; si cambias wiring/deps en caliente, acordate de resetear cache en tests cuando corresponda.
- Hay basura operativa en el repo (`__pycache__`, artefactos en `opt/__MACOSX`); no la tomes como fuente de verdad ni la mezcles en cambios funcionales.

## 12) Siguientes pasos recomendados
- Refactorizar `specialist` para depender menos de strings fragiles y mas de `artifacts/evidence` estructurados.
- Darle al `DOCS_AGENT` una salida estructurada minima (evidence/artifacts/trace) en vez de depender solo del path ReAct.
- Evaluar desacoplar mejor el manejo de DB session del graph si empieza a crecer el numero de nodos con acceso a datos.
- Si se endurece el routing, mover mas decisiones del `supervisor` a estado estructurado y menos a matching textual.

## 13) Criterio de done
Un cambio se considera terminado cuando:
- respeta limites de capa,
- pasa validaciones de calidad,
- no rompe contratos,
- mejora o conserva la trazabilidad,
- y deja contexto suficiente para mantenimiento futuro.

## 14) AGENTS especificos por carpeta
Este archivo define reglas globales. Si existe un `AGENTS.md` mas especifico para una carpeta, ese archivo tiene prioridad dentro de su alcance.

- Backend (`src/app/`): `src/app/AGENTS.md`
- Frontend (`frontend/`): `frontend/AGENTS.md`
