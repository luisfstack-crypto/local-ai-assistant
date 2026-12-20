# Local AI Assistant

**Privacy-first AI assistant for local workflow management.**

Asistente de IA centrado en la privacidad para gestionar flujos de trabajo locales.

[English](README.md) · [Español](README.es.md)

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-REST-009688)
![Ollama](https://img.shields.io/badge/Ollama-local-black)
![SQLite](https://img.shields.io/badge/SQLite-database-003B57)
![ChromaDB](https://img.shields.io/badge/ChromaDB-RAG-orange)
![pytest](https://img.shields.io/badge/pytest-tests-0A9EDC)

## Descripción

Local AI Assistant es un simulador de flujos administrativos con CLI y API REST local que conecta solicitudes en lenguaje natural con lógica de negocio de Python. Ayuda a reducir tareas repetitivas de registro, detectar datos incompletos y consultar documentación operativa dispersa, manteniendo la inferencia y el almacenamiento en el equipo local por defecto.

## Funcionalidades

- Creación, listado y actualización de trámites en SQLite.
- Backend FastAPI versionado con CRUD, filtros, paginación, estadísticas y documentación interactiva.
- Comprobación de presencia de CURP, RFC y NSS y simulación del procesamiento automático.
- Consulta de colas pendientes, en revisión manual y fallidas.
- Generación de reportes de texto y métricas administrativas agregadas.
- Consulta de documentación interna mediante generación aumentada por recuperación (RAG).
- Function Calling nativo de Ollama o alternativa JSON, con telemetría en la terminal Rich.

## Tecnologías y arquitectura

FastAPI expone la interfaz REST con validación Pydantic de solicitudes y respuestas. Python orquesta el flujo; Ollama proporciona chat y embeddings a través de su API HTTP (Requests). SQLite almacena trámites y entradas de auditoría, ChromaDB almacena vectores de conocimiento, Rich presenta la CLI, python-dotenv carga la configuración y pytest verifica el backend.

```mermaid
flowchart TD
    U[Operador] --> C[Terminal Rich]
    W[Cliente HTTP] --> A[FastAPI /api/v1]
    C --> H[Servicio de chat compartido]
    A --> H
    H --> O[Chat Ollama]
    H --> R[Router de herramientas registradas]
    R --> T[Diez herramientas administrativas]
    T --> S[Servicios]
    A --> S
    S --> D[(SQLite)]
    S --> F[Reportes TXT]
    T --> V[Recuperador RAG]
    A --> V
    V --> E[Embeddings de Ollama]
    V --> B[(ChromaDB)]
    K[Base de conocimiento] --> I[Ingesta]
    I --> E
    I --> B
```

### RAG

La ingesta lee la base de conocimiento incluida, la fragmenta por párrafos con un breve solapamiento, obtiene embeddings de Ollama y los almacena en la colección persistente `system_knowledge`. Cuando el router selecciona `buscar_conocimiento_sistema`, el recuperador vectoriza la pregunta y busca los dos fragmentos más cercanos por similitud vectorial. El contexto se incluye en el prompt de síntesis junto con la pregunta original. Vuelve a indexar después de editar la base de conocimiento. Cambiar el modelo de embeddings puede requerir un índice independiente o respaldar y reconstruir el existente.

### Function Calling

La solicitud de enrutamiento envía las definiciones de herramientas a Ollama en los modos `auto` o `nativo_tools`. Si el enrutamiento nativo falla o devuelve solo texto, se utiliza un prompt JSON. Configura `FC_MODE=prompt` para utilizar directamente el modo JSON.

Ejemplo de resultado del enrutamiento:

```json
{"tool_name": "crear_tramite", "arguments": {"nombre": "Ana García", "tipo_tramite": "licencia"}}
```

El router verifica el nombre registrado, detecta parámetros faltantes, descarta argumentos desconocidos y ejecuta la función Python. Una segunda solicitud a Ollama resume el resultado en español, o la CLI muestra un error o solicita los datos faltantes.

| Herramienta | Propósito |
| --- | --- |
| `crear_tramite` | Crear un trámite |
| `listar_tramites` | Listar registros con filtro opcional de estado |
| `cambiar_estado_tramite` | Actualizar estado |
| `validar_datos_tramite` | Comprobar identificadores obligatorios |
| `procesar_tramite_simulado` | Derivar a completado o revisión manual |
| `obtener_tramites_pendientes` | Colas pendientes y de revisión manual |
| `obtener_tramites_fallidos` | Cola de fallos |
| `generar_reporte_cierre` | Exportar reporte TXT |
| `generar_resumen_del_dia` | Métricas agregadas de la base de datos |
| `buscar_conocimiento_sistema` | Recuperar documentación interna |

## Estructura del proyecto

```text
local-ai-assistant/
├── app/
│   ├── api.py             # FastAPI REST API
│   ├── api_models.py      # REST Pydantic schemas
│   ├── main.py            # Orquestador de terminal
│   ├── config.py          # Entorno y rutas
│   ├── database.py        # Esquema y conexiones SQLite
│   ├── logger.py          # Registro de ejecución
│   ├── models.py          # Esquema Pydantic
│   ├── llm/               # Cliente Ollama, prompts y router
│   ├── rag/               # Fuente, ingesta y recuperación
│   ├── services/          # Lógica de datos y reportes
│   └── tools/             # Operaciones administrativas
├── docs/en/              # API reference (EN)
├── docs/es/              # API reference (ES)
├── docs/archive/          # Documentación académica original
├── tests/                 # Pruebas automatizadas
├── probar_function_calling.py
├── run_api.sh
├── setup_project.sh
├── requirements.txt
├── .env.example
├── README.md
└── ROADMAP.md
```

Las bases de datos y los reportes se generan en `storage/`, y el registro de ejecución en `logs/`. Git ignora ambos directorios.

## Instalación en Linux Mint

Utiliza Bash y Python 3.10–3.12 (Linux Mint 22.x incluye Python 3.12). Instala Python y el soporte para entornos virtuales.

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip git build-essential python3-dev
git clone https://github.com/luisfstack-crypto/local-ai-assistant.git
cd local-ai-assistant
bash setup_project.sh
source .venv/bin/activate
```

El script crea el entorno virtual, instala las dependencias Python y crea `.env` si aún no existe. También es posible hacerlo manualmente:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

### Configuración de Ollama

Instala Ollama siguiendo la [guía oficial para Linux](https://docs.ollama.com/linux). Comprueba el servicio y los modelos instalados:

```bash
systemctl status ollama
ollama list
```

Si ejecutas Ollama manualmente, inicia `ollama serve` en otra terminal. Utiliza modelos ya instalados o, si es necesario, descarga manualmente los recomendados:

```bash
ollama pull llama3.2
ollama pull nomic-embed-text
```

Edita `.env` para seleccionar el servicio local, modelo de chat, modelo de embeddings, ruta SQLite y modo de Function Calling. Los valores predeterminados son:

```dotenv
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2
EMBEDDING_MODEL=nomic-embed-text
FC_MODE=auto
```

Indexa la documentación y después inicia el asistente:

```bash
python -m app.rag.ingest
python -m app.main
```

## Backend REST

En el entorno virtual existente instala las dependencias actualizadas e inicia el servidor:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
./run_api.sh
# Alternativamente:
python -m uvicorn app.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Abre [Swagger UI](http://127.0.0.1:8000/docs), [ReDoc](http://127.0.0.1:8000/redoc) o el [esquema OpenAPI](http://127.0.0.1:8000/openapi.json).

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

Las operaciones SQLite funcionan incluso con Ollama desconectado. Chat y búsqueda requieren los modelos instalados y la búsqueda requiere el índice de conocimiento. Las modificaciones por chat requieren `allow_mutations: true`. La eliminación requiere `X-Confirm-Delete: true`. Consulta la [referencia de la API](docs/es/api-reference.md) para todos los endpoints y códigos de error.

### Variables de entorno

| Variable | Predeterminado | Propósito |
| --- | --- | --- |
| DATABASE_PATH | storage/app_data.db | Archivo SQLite |
| LOGS_DIR | logs | Directorio de registros de ejecución |
| OLLAMA_BASE_URL | http://localhost:11434 | Endpoint HTTP local de Ollama |
| OLLAMA_MODEL | llama3.2 | Modelo de conversación |
| EMBEDDING_MODEL | nomic-embed-text | Modelo de embeddings |
| FC_MODE | auto | Herramientas nativas con alternativa JSON |
| API_PORT | 8000 | Puerto utilizado por run_api.sh |
| API_CORS_ORIGINS | http://localhost:5173,http://127.0.0.1:5173 | Orígenes Vite de confianza |
| OLLAMA_DISCOVERY_TIMEOUT | 3 | Tiempo de descubrimiento de modelos en segundos |
| OLLAMA_CHAT_TIMEOUT | 60 | Tiempo de chat en segundos por solicitud HTTP |
| OLLAMA_EMBED_TIMEOUT | 15 | Tiempo de embeddings en segundos por solicitud HTTP |

## Ejemplos de uso

La interfaz y las respuestas actuales están en español. Prueba las siguientes solicitudes con datos ficticios:

- `Crea un trámite para Ana García de tipo licencia`
- `Lista los trámites pendientes`
- `Valida el trámite 1` (sustituye el 1 por un ID existente)
- `Procesa el trámite 1 automáticamente`
- `Genera el reporte de cierre`
- `¿Cómo funciona la máquina de estados del sistema?`

Escribe `exit` o `quit` para cerrar el asistente.

## Pruebas

```bash
python -m pytest tests/ -v
```

Las pruebas automatizadas utilizan bases SQLite temporales y respuestas controladas del modelo y RAG. No requieren un servicio Ollama activo ni modelos descargados.

Para verificar Function Calling con Ollama real, inicia el servicio e indexa la documentación primero. Usa una base nueva para el script manual, que crea y actualiza registros:

```bash
DATABASE_PATH="$(mktemp -d)/manual.db" python probar_function_calling.py
```

## Privacidad y limitaciones

- Por defecto, el chat y los embeddings se envían a Ollama en localhost y los datos se persisten localmente. La telemetría anonimizada de ChromaDB está desactivada. La instalación y descarga de modelos requieren internet.
- Cambiar `OLLAMA_BASE_URL` puede enviar consultas, identificadores y contexto recuperado a otro equipo. El registro de ejecución recoge metadatos operativos sin guardar prompts, argumentos ni resultados de herramientas. Las bases y los logs anteriores pueden contener datos personales y se almacenan sin cifrado a nivel de aplicación. Utiliza registros ficticios en este prototipo.
- El enrutamiento depende del modelo y del hardware. Se ejecuta la primera llamada nativa por solicitud y las solicitudes son independientes.
- La validación de identificadores comprueba su presencia. El procesamiento es simulado, sin integraciones gubernamentales externas ni restricciones obligatorias de transición de estados.
- El RAG cubre la documentación estática incluida. Las respuestas y resúmenes del modelo pueden ser inexactos.
- El resumen del día agrega todos los registros almacenados. La autenticación y la gestión multiusuario de producción quedan fuera del alcance actual.

## Roadmap

Consulta [ROADMAP.md](ROADMAP.md) para conocer la API completada y los planes de interfaz web, panel administrativo, contenerización, CI e interfaz de terminal bilingüe previstos.

## Autor

**Ek Pech Luis Alfonso**

[GitHub — luisfstack-crypto](https://github.com/luisfstack-crypto)
