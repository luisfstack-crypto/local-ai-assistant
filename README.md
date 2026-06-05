# Gestor Inteligente de Trámites Locales

Asistente administrativo offline con **Function Calling** y **RAG** local mediante Ollama.

El sistema permite gestionar trámites administrativos desde terminal usando lenguaje natural:
crear registros, listarlos, cambiar estados, validar datos, generar reportes y consultar
la base de conocimiento del sistema, todo sin conexión a internet.

---

## Requisitos

- Python 3.10+
- SQLite3
- Ollama instalado y corriendo
- Modelos descargados:
  ```bash
  ollama pull llama3.2          # Modelo recomendado para Function Calling (3B)
  ollama pull nomic-embed-text # Modelo para embeddings RAG
  ```
  > **Alternativa ligera (posibles fallos en JSON complejo)**:
  > ```bash
  > ollama pull llama3.2:1b
  > export OLLAMA_MODEL=llama3.2:1b
  > ```

---

## Instalación

```bash
cd ~/Escritorio/python
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Configuración

Copia el archivo de ejemplo y ajústalo si es necesario:

```bash
cp .env.example .env
# Edita .env para cambiar modelo, URL de Ollama, etc.
```

---

## Ejecución

### 1. Ingestar la base de conocimiento RAG (solo la primera vez)
```bash
python app/rag/ingest.py
```

### 2. Iniciar la CLI
```bash
# Linux / macOS
python app/main.py

# Windows PowerShell
$env:FC_MODE="nativo_tools"; $env:OLLAMA_MODEL="llama3.2"; python app/main.py
```

### 3. Ejecutar pruebas unitarias
```bash
python -m pytest tests/ -v
```

### 4. Ejecutar pruebas manuales
```bash
# Linux / macOS
python probar_function_calling.py

# Windows PowerShell
$env:FC_MODE="nativo_tools"; $env:OLLAMA_MODEL="llama3.2"; python probar_function_calling.py
```

---

## ¿Cómo funciona el Function Calling?

```
Usuario  ──>  Ollama (IA local)  ──>  JSON/tool_call  ──>  Backend router  ──>  Función Python  ──>  Resultado real
    │                                                                                                       │
    └───────────────────────────────────  Respuesta final ←  Ollama sintetiza  ←─────────────────────────────┘
```

El sistema soporta **dos modos** de Function Calling:

1. **Modo nativo tools** (recomendado): Usa el parámetro `tools` de la API de Ollama.
   El modelo genera `tool_calls` estructurados de forma nativa.

2. **Modo fallback por prompt**: Si el modo nativo falla, el sistema usa un prompt
   para que el modelo genere JSON con `tool_name` y `arguments`.

---

## Funciones disponibles para la IA (10 herramientas)

| Función | Descripción |
|---------|-------------|
| `crear_tramite` | Crea un nuevo trámite en la base de datos |
| `listar_tramites` | Lista trámites con filtro opcional por estado |
| `cambiar_estado_tramite` | Cambia el estado de un trámite |
| `validar_datos_tramite` | Valida CURP, RFC y NSS de un trámite |
| `procesar_tramite_simulado` | Ejecuta el pipeline automático de procesamiento |
| `obtener_tramites_pendientes` | Obtiene cola de pendientes y revisión manual |
| `obtener_tramites_fallidos` | Obtiene trámites fallidos |
| `generar_reporte_cierre` | Genera archivo .txt de cierre administrativo |
| `generar_resumen_del_dia` | Calcula métricas del día |
| `buscar_conocimiento_sistema` | Consulta RAG sobre arquitectura del sistema |

---

## Estructura del proyecto

```
python/
├── app/
│   ├── config.py            # Configuración (Ollama, rutas, modelos)
│   ├── database.py          # Inicialización SQLite + esquema
│   ├── logger.py            # Logging persistente
│   ├── main.py              # CLI principal (orquestador)
│   ├── models.py            # Schemas Pydantic
│   ├── llm/
│   │   ├── ollama_client.py # Cliente Ollama (tools nativo + fallback)
│   │   ├── prompts.py       # Prompts del sistema
│   │   └── tool_router.py   # Router de herramientas + validación
│   ├── rag/
│   │   ├── ingest.py        # Ingesta de ChromaDB
│   │   ├── knowledge_base.txt
│   │   └── retriever.py     # Consultas vectoriales
│   ├── services/
│   │   ├── tramite_service.py
│   │   └── report_service.py
│   └── tools/
│       ├── tramite_tools.py
│       ├── validation_tools.py
│       └── report_tools.py
├── logs/                    # Logs de ejecución
├── storage/                 # Bases de datos y reportes
├── tests/                   # Pruebas unitarias
├── probar_function_calling.py  # Script de pruebas manuales
├── .env.example
└── requirements.txt
```
