# Local AI Assistant

**Privacy-first AI assistant for local workflow management.**

[English](README.md) · [Español](README.es.md)

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![Ollama](https://img.shields.io/badge/Ollama-local-black)
![SQLite](https://img.shields.io/badge/SQLite-database-003B57)
![ChromaDB](https://img.shields.io/badge/ChromaDB-RAG-orange)
![pytest](https://img.shields.io/badge/pytest-tests-0A9EDC)

## Overview

Local AI Assistant is a terminal-based administrative workflow simulator that connects natural-language requests to Python business logic. It addresses repetitive record management, incomplete application data and fragmented access to operational documentation, while keeping inference and storage on a local machine by default.

## Features

- Create, list and update administrative procedure records in SQLite.
- Check the presence of CURP, RFC and NSS identifiers, and simulate automated processing.
- Retrieve pending, manual-review and failed queues.
- Generate text reports and aggregate administrative metrics.
- Answer questions about internal documentation using Retrieval-Augmented Generation (RAG).
- Route requests through native Ollama Function Calling or JSON fallback, with execution telemetry in the Rich terminal.

## Technology and architecture

Python orchestrates the workflow. Ollama provides chat and embeddings through its HTTP API (Requests). SQLite stores procedure records and audit entries, ChromaDB stores knowledge vectors, Rich renders the CLI, python-dotenv loads settings and pytest exercises the backend.

```mermaid
flowchart TD
    U[Operator] --> C[Rich CLI]
    C --> O[Ollama chat: routing]
    O --> R[Python tool router]
    R --> T[Administrative tools]
    T --> S[Services]
    S --> D[(SQLite)]
    S --> F[TXT reports]
    R --> V[RAG retriever]
    K[knowledge_base.txt] --> I[Ingestion]
    I --> E[Ollama embeddings]
    V --> E
    E --> B[(ChromaDB)]
    B --> V
    V --> C
    S --> C
    C --> L[Ollama chat: synthesis]
    L --> U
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
│   ├── main.py            # Terminal orchestrator
│   ├── config.py          # Environment and paths
│   ├── database.py        # SQLite schema and connections
│   ├── logger.py          # Execution logging
│   ├── models.py          # Pydantic schema
│   ├── llm/               # Ollama client, prompts and router
│   ├── rag/               # Knowledge source, ingestion and retrieval
│   ├── services/          # Database and reporting logic
│   └── tools/             # Callable administrative operations
├── docs/archive/          # Original academic documentation
├── tests/                 # Automated tests
├── probar_function_calling.py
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
- Changing `OLLAMA_BASE_URL` can send queries, identifiers and retrieved context to another host. Logs and databases may contain input data and are stored without application-level encryption. Use fictional records for this prototype.
- Natural-language routing depends on the model and hardware. Only the first native tool call is executed per request; requests are independent.
- Identifier validation checks presence only. Processing is a simulation, with no external government integrations or enforced state-transition graph.
- The RAG corpus covers the bundled static documentation. Answers and model-generated summaries can be inaccurate.
- The daily summary currently aggregates all stored records. Authentication and a production-grade multi-user workflow are outside the current scope.

## Roadmap

See [ROADMAP.md](ROADMAP.md) for planned API, web interface, dashboard, containerization, CI and bilingual terminal support.

## Author

**Ek Pech Luis Alfonso**

[GitHub — luisfstack-crypto](https://github.com/luisfstack-crypto)
