# Referencia de la API REST

[English](../en/api-reference.md) · [README en español](../../README.es.md)

La API escucha en `http://127.0.0.1:8000` por defecto. Iníciala con `./run_api.sh` desde la raíz del proyecto tras instalar las dependencias en `.venv`. Documentación interactiva en [Swagger UI](http://127.0.0.1:8000/docs), [ReDoc](http://127.0.0.1:8000/redoc) y [OpenAPI JSON](http://127.0.0.1:8000/openapi.json).

Todos los endpoints de negocio utilizan el prefijo `/api/v1`. Los cuerpos JSON requieren `Content-Type: application/json`. Los ejemplos utilizan datos ficticios.

## Endpoints

| Método y ruta | Éxito | Propósito |
| --- | --- | --- |
| GET /health | 200 | Comprobar la API y SQLite |
| GET /status | 200 | Disponibilidad de SQLite, Ollama y modelos configurados |
| GET /models | 200 | Detectar modelos instalados en Ollama |
| POST /chat | 200 | Ejecutar una herramienta registrada y sintetizar una respuesta |
| GET /workflows | 200 | Listar, filtrar y paginar trámites |
| POST /workflows | 201 | Crear un trámite |
| GET /workflows/{workflow_id} | 200 | Consultar un trámite |
| PATCH /workflows/{workflow_id} | 200 | Actualizar campos seleccionados |
| DELETE /workflows/{workflow_id} | 204 | Eliminar un trámite con confirmación explícita |
| POST /search | 200 | Recuperar conocimiento de ChromaDB |
| GET /statistics | 200 | Calcular métricas de trámites |

## Sistema

```bash
API=http://127.0.0.1:8000/api/v1
curl "$API/health"
curl "$API/status"
curl "$API/models"
```

Respuesta de salud:

```json
{"status":"ok","database":"ok"}
```

Ejemplo de estado con Ollama desconectado (HTTP 200):

```json
{
  "status": "degraded",
  "database": "ok",
  "ollama_available": false,
  "ollama_error": "Ollama is unavailable.",
  "models": [],
  "chat_model": "llama3.2",
  "embedding_model": "nomic-embed-text",
  "chat_available": false,
  "embedding_available": false
}
```

`/models` devuelve la lista y los campos de disponibilidad de modelos cuando Ollama responde. Si falta un modelo configurado, su disponibilidad es false. Los nombres sin etiqueta se asocian con `:latest`.

## Trámites

```bash
curl -X POST "$API/workflows" -H 'Content-Type: application/json' \
  -d '{"applicant_name":"Ana García","procedure_type":"licencia","priority":"high"}'
curl "$API/workflows?status=pending&priority=high&limit=20&offset=0"
curl "$API/workflows/1"
curl -X PATCH "$API/workflows/1" -H 'Content-Type: application/json' \
  -d '{"status":"completed","remarks":"Revisado"}'
curl -X DELETE "$API/workflows/1" -H 'X-Confirm-Delete: true'
```

Sustituye 1 por el ID devuelto al crear. POST devuelve el registro y la cabecera Location. PATCH devuelve el registro actualizado. Ejemplo de estructura (fechas generadas por SQLite):

```json
{
  "id": 1,
  "applicant_name": "Ana García",
  "procedure_type": "licencia",
  "curp": null,
  "rfc": null,
  "nss": null,
  "status": "pending",
  "priority": "high",
  "result": null,
  "remarks": null,
  "processed_by_automation": 0,
  "error_message": null,
  "created_at": "2026-12-20T22:36:08",
  "updated_at": "2026-12-20T22:36:08"
}
```

- Obligatorios al crear: applicant_name (2–200 caracteres), procedure_type (1–100).
- Estados: pending, processing, completed, rejected, manual_review y failed. Predeterminado pending.
- Prioridades: low, medium y high. Predeterminado medium.
- Identificadores opcionales CURP, RFC y NSS (1–64 caracteres). Se comprueba su presencia.
- Campos opcionales result, remarks y error_message (hasta 4000 caracteres). processed_by_automation admite 0 o 1.
- PATCH acepta los mismos campos individualmente, rechaza objetos vacíos y permite null para campos anulables. SQLite gestiona IDs y fechas.
- El listado admite filtros exactos status, priority y procedure_type. Orden por ID descendente, limit de 1–100 (20 por defecto) y offset >= 0 (0 por defecto). Si está vacío se devuelve `{"items":[],"total":0,"limit":20,"offset":0}`. Total cuenta los registros filtrados antes de paginar.
- DELETE requiere la cabecera de confirmación. Devuelve una respuesta sin cuerpo.

## Chat y búsqueda

```bash
curl -X POST "$API/chat" -H 'Content-Type: application/json' \
  -d '{"message":"Lista los trámites pendientes"}'
curl -X POST "$API/search" -H 'Content-Type: application/json' \
  -d '{"query":"¿Cómo funciona la máquina de estados?","top_k":2}'
```

Chat requiere el modelo de conversación configurado. El mensaje admite 1–4000 caracteres. El modelo puede seleccionar una de las diez herramientas registradas. Se rechazan herramientas desconocidas y argumentos inválidos. Por defecto, chat requiere permiso explícito para crear o actualizar trámites, simular su procesamiento o escribir reportes. Añade `"allow_mutations":true` cuando el usuario haya autorizado la operación. DELETE solo está disponible mediante el endpoint REST con confirmación.

La respuesta contiene `response`, `tool`, `mode`, `needs_input`, `confirmation_required`, `tool_executed`, `tool_result` y `synthesis_error`. Si faltan datos o permiso, devuelve HTTP 200 con `needs_input: true`. Si una herramienta concluye pero falla la síntesis, se devuelve su resultado junto a `synthesis_error`. Comprueba el resultado antes de reintentar.

Ejemplo de respuesta de chat con un modelo simulado que selecciona una herramienta autorizada:

```json
{
  "response": "Trámite listo.",
  "tool": "crear_tramite",
  "mode": "nativo_tools",
  "needs_input": false,
  "confirmation_required": false,
  "tool_executed": true,
  "tool_result": {
    "success": true,
    "procedure_id": 1,
    "message": "Trámite insertado en base de datos."
  },
  "synthesis_error": null
}
```

La búsqueda requiere el modelo de embeddings configurado y el índice local. Ejecuta `python -m app.rag.ingest` tras preparar el modelo. La consulta admite 1–4000 caracteres y top_k de 1–20 (2 por defecto). Campos de respuesta: `context_injected`, `latency_ms`, `top_k`, `chunks_found` y `found`.

## Estadísticas

```bash
curl "$API/statistics"
curl "$API/statistics?limit=100"
```

Respuesta con base vacía:

```json
{"total_records":0,"completed":0,"pending":0,"failed":0,"automated_count":0}
```

El límite opcional (1–10000) restringe las métricas a los registros más recientes. Sin límite, abarca toda la base de datos.

## Errores e integración

| HTTP | Significado |
| --- | --- |
| 403 | Falta confirmar la eliminación o el origen del navegador no está permitido |
| 404 | El trámite no existe |
| 422 | Validación fallida; detail contiene una lista de errores por campo |
| 502 | Respuesta inválida de Ollama o error de ejecución de herramienta |
| 503 | Ollama, modelo requerido, SQLite o índice de conocimiento no disponible |
| 504 | Tiempo de espera de Ollama agotado |

Por ejemplo, con Ollama desconectado, el descubrimiento de modelos o chat devuelve `{"detail":"Ollama is unavailable."}`. Salud, CRUD y estadísticas funcionan únicamente con SQLite.

CORS permite los orígenes locales de Vite en el puerto 5173 por defecto. Usa `API_CORS_ORIGINS` para otros orígenes de desarrollo de confianza. La API escucha en loopback y carece de autenticación multiusuario. El esquema OpenAPI permite generar tipos TypeScript más adelante. Utiliza clientes locales de confianza y conserva Ollama en el equipo local.
