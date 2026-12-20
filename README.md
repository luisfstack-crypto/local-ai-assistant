# Local AI Assistant

**Privacy-first AI assistant for local workflow management.**

[English](README.md) · [Español](README.es.md)

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-REST-009688)
![Ollama](https://img.shields.io/badge/Ollama-local-black)
![SQLite](https://img.shields.io/badge/SQLite-database-003B57)
![ChromaDB](https://img.shields.io/badge/ChromaDB-RAG-orange)
![pytest](https://img.shields.io/badge/pytest-tests-0A9EDC)

## Overview

Local AI Assistant is a local CLI and REST API for administrative workflow simulation that connects natural-language requests to Python business logic. It addresses repetitive record management, incomplete application data and fragmented access to operational documentation, while keeping inference and storage on a local machine by default.

## Features

- Create, list and update administrative procedure records in SQLite.
- Versioned FastAPI backend with CRUD, filtering, pagination, statistics and interactive documentation.
- Check the presence of CURP, RFC and NSS identifiers, and simulate automated processing.
- Retrieve pending, manual-review and failed queues.
- Generate text reports and aggregate administrative metrics.
- Answer questions about internal documentation using Retrieval-Augmented Generation (RAG).
- Route requests through native Ollama Function Calling or JSON fallback, with execution telemetry in the Rich terminal.

## Technology and architecture

FastAPI exposes the REST interface with Pydantic request and response validation. Python orchestrates the workflow. Ollama provides chat and embeddings through its HTTP API (Requests). SQLite stores procedure records and audit entries, ChromaDB stores knowledge vectors, Rich renders the CLI, python-dotenv loads settings and pytest exercises the backend.

```mermaid
flowchart TD
    U[Operator] --> C[Rich CLI]
    W[HTTP client] --> A[FastAPI /api/v1]
    C --> H[Shared chat service]
    A --> H
    H --> O[Ollama chat]
    H --> R[Allowlisted tool router]
    R --> T[Ten administrative tools]
    T --> S[Services]
    A --> S
    S --> D[(SQLite)]
    S --> F[TXT reports]
    T --> V[RAG retriever]
    A --> V
    V --> E[Ollama embeddings]
    V --> B[(ChromaDB)]
    K[Knowledge base] --> I[Ingestion]
    I --> E
    I --> B
```

### RAG

The ingestion script reads the bundled knowledge base, splits it into paragraphs with a short overlap, obtains embeddings from Ollama and stores them in the persistent `system_knowledge` collection. When the router selects `buscar_conocimiento_sistema`, the retriever embeds the question and searches for the two closest chunks by vector similarity. The context is passed to the synthesis prompt with the original question. Reindex after editing the knowledge base. A different embedding model may require a separate index or backup and rebuild.

### Function Calling

The routing request sends the tool definitions to Ollama in `auto` or `nativo_tools` mode. If native routing fails or returns only text, a JSON routing prompt is used. Set `FC_MODE=prompt` to choose JSON routing directly.

For example, a routing result can be:

```json
{"tool_name": "crear_tramite", "arguments": {"nombre": "Ana García", "tipo_tramite": "licencia"}}
```

The router checks the registered tool name, detects missing parameters, discards unknown arguments and invokes the Python function. A second Ollama request summarizes the execution result in Spanish, or the CLI displays an error or request for missing information.

| Tool | Purpose |
| --- | --- |
| `crear_tramite` | Create a procedure |
| `listar_tramites` | List records with optional status filter |
| `cambiar_estado_tramite` | Update status |
| `validar_datos_tramite` | Check required identifiers |
| `procesar_tramite_simulado` | Route to completed or manual review |
| `obtener_tramites_pendientes` | Pending and manual-review queues |
| `obtener_tramites_fallidos` | Failed queue |
| `generar_reporte_cierre` | Export a TXT report |
| `generar_resumen_del_dia` | Aggregate current database metrics |
| `buscar_conocimiento_sistema` | Retrieve internal documentation |

## Project structure

```text
local-ai-assistant/
├── app/
│   ├── api.py             # FastAPI REST API
│   ├── api_models.py      # REST Pydantic schemas
│   ├── main.py            # Terminal orchestrator
│   ├── config.py          # Environment and paths
│   ├── database.py        # SQLite schema and connections
│   ├── logger.py          # Execution logging
│   ├── models.py          # Pydantic schema
│   ├── llm/               # Ollama client, prompts and router
│   ├── rag/               # Knowledge source, ingestion and retrieval
│   ├── services/          # Database and reporting logic
│   └── tools/             # Callable administrative operations
├── docs/en/              # API reference (EN)
├── docs/es/              # API reference (ES)
├── docs/archive/          # Original academic documentation
├── tests/                 # Automated tests
├── probar_function_calling.py
├── run_api.sh
├── setup_project.sh
├── requirements.txt
├── .env.example
├── README.es.md
└── ROADMAP.md
```

Generated databases and reports live under `storage/`, and execution logs under `logs/`. Both directories are ignored by Git.

## Installation on Linux Mint

Use Bash and Python 3.10–3.12 (Python 3.12 is included in Linux Mint 22.x). Install system Python and virtual environment support.

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip git build-essential python3-dev
git clone https://github.com/luisfstack-crypto/local-ai-assistant.git
cd local-ai-assistant
bash setup_project.sh
source .venv/bin/activate
```

The setup script creates the virtual environment, installs the Python dependencies and creates `.env` only when missing. Alternatively:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

### Ollama configuration

Install Ollama using the [official Linux installation guide](https://docs.ollama.com/linux). Check the service and installed models:

```bash
systemctl status ollama
ollama list
```

If running Ollama manually, start `ollama serve` in a separate terminal. Use already installed models or, if needed, download these recommended models manually:

```bash
ollama pull llama3.2
ollama pull nomic-embed-text
```

Edit `.env` to select the local endpoint, chat model, embedding model, SQLite path and Function Calling mode. The defaults are:

```dotenv
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2
EMBEDDING_MODEL=nomic-embed-text
FC_MODE=auto
```

Index the documentation, then start the assistant:

```bash
python -m app.rag.ingest
python -m app.main
```

## REST backend

In the existing virtual environment, install the updated dependencies and start the server:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
./run_api.sh
# Alternatively:
python -m uvicorn app.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open [Swagger UI](http://127.0.0.1:8000/docs), [ReDoc](http://127.0.0.1:8000/redoc) or the [OpenAPI schema](http://127.0.0.1:8000/openapi.json).

```bash
API=http://127.0.0.1:8000/api/v1
curl "$API/health"
curl "$API/status"
curl "$API/workflows?status=pending&limit=20&offset=0"
curl -X POST "$API/workflows" -H 'Content-Type: application/json' \
  -d '{"applicant_name":"Ana García","procedure_type":"licencia"}'
curl "$API/statistics"
curl -X POST "$API/chat" -H 'Content-Type: application/json' \
  -d '{"message":"Lista los trámites pendientes"}'
```

SQLite operations work even when Ollama is offline. Chat and knowledge search require installed models, and search requires the indexed knowledge base. Chat mutations require explicit `allow_mutations: true`; deletion requires `X-Confirm-Delete: true`. See the [API reference](docs/en/api-reference.md) for all endpoints and error codes.

### Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| DATABASE_PATH | storage/app_data.db | SQLite file path |
| LOGS_DIR | logs | Execution log directory |
| OLLAMA_BASE_URL | http://localhost:11434 | Local Ollama HTTP endpoint |
| OLLAMA_MODEL | llama3.2 | Chat model |
| EMBEDDING_MODEL | nomic-embed-text | Embedding model |
| FC_MODE | auto | Native tools with JSON fallback |
| API_PORT | 8000 | Port used by run_api.sh |
| API_CORS_ORIGINS | http://localhost:5173,http://127.0.0.1:5173 | Trusted Vite origins |
| OLLAMA_DISCOVERY_TIMEOUT | 3 | Model discovery timeout in seconds |
| OLLAMA_CHAT_TIMEOUT | 60 | Chat timeout in seconds per HTTP request |
| OLLAMA_EMBED_TIMEOUT | 15 | Embedding timeout in seconds per HTTP request |

## Usage examples

The existing CLI and tool responses are in Spanish. Try the following requests using fictional records:

- `Crea un trámite para Ana García de tipo licencia`
- `Lista los trámites pendientes`
- `Valida el trámite 1` (replace 1 with an actual procedure ID)
- `Procesa el trámite 1 automáticamente`
- `Genera el reporte de cierre`
- `¿Cómo funciona la máquina de estados del sistema?`

Type `exit` or `quit` to close the assistant.

## Tests

```bash
python -m pytest tests/ -v
```

The automated tests use temporary SQLite databases and controlled model/RAG responses. No running Ollama service or downloaded model is required for them.

For live Function Calling checks, start Ollama and index the knowledge base first. Use a fresh database for the manual script, which creates and updates records:

```bash
DATABASE_PATH="$(mktemp -d)/manual.db" python probar_function_calling.py
```

## Privacy and limitations

- By default, chat and embeddings are sent to Ollama on localhost and data is persisted locally. ChromaDB anonymized telemetry is disabled. Installation and model downloads require internet access.
- Changing `OLLAMA_BASE_URL` can send queries, identifiers and retrieved context to another host. The application logs operational metadata without recording prompts, tool arguments or results. Databases and older logs may contain personal data and are stored without application-level encryption. Use fictional records for this prototype.
- Natural-language routing depends on the model and hardware. Only the first native tool call is executed per request; requests are independent.
- Identifier validation checks presence only. Processing is a simulation, with no external government integrations or enforced state-transition graph.
- The RAG corpus covers the bundled static documentation. Answers and model-generated summaries can be inaccurate.
- The daily summary currently aggregates all stored records. Authentication and a production-grade multi-user workflow are outside the current scope.

## Roadmap

See [ROADMAP.md](ROADMAP.md) for completed API work and planned web interface, dashboard, containerization, CI and bilingual terminal support.

## Author

**Ek Pech Luis Alfonso**

[GitHub — luisfstack-crypto](https://github.com/luisfstack-crypto)
