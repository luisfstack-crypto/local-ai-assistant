# Revisión del tercer entregable: Function Calling

## 1. Resumen general del proyecto

**Nombre:** Gestor Inteligente de Trámites Locales (Local Intelligent Procedure Manager)

El proyecto es un asistente administrativo con interfaz de línea de comandos (CLI) que utiliza una IA local (Ollama con llama3.2:1b) para interpretar solicitudes de un operador y ejecutar funciones reales de backend sobre una base de datos SQLite de trámites ficticios. El sistema simula la gestión de procedimientos administrativos: crear trámites, listarlos, cambiar estados, validar datos CURP/RFC/NSS, generar reportes físicos .txt, y consultar métricas del día. También incluye un sistema RAG con ChromaDB para responder preguntas sobre la arquitectura del sistema.

**Problema que intenta resolver:** Automatizar tareas administrativas repetitivas en despachos legales/oficinas públicas usando IA local, eliminando la dependencia de servicios cloud, garantizando privacidad de datos y reduciendo costos por tokens.

**Tecnologías principales:**
- **Lenguaje:** Python 3.12
- **Framework/Librerías:** chromadb, requests, pydantic, rich, sqlite3
- **Backend:** Lógica Python con SQLite (app_data.db)
- **Frontend:** CLI (Rich para interfaz en terminal)
- **IA Local:** Ollama con modelo llama3.2:1b
- **RAG:** ChromaDB + nomic-embed-text para embeddings
- **Base de datos:** SQLite (transaccional) + ChromaDB (vectorial)
- **Arquitectura:** Sin framework web, todo en Python puro con módulos organizados

---

## 2. Cumplimiento de la rúbrica

| Criterio evaluado | Evidencia encontrada en el código | Nivel estimado | Justificación |
|---|---|---|---|
| **Function Calling real** | `app/llm/tool_router.py` implementa `route_and_execute()` que parsea JSON, valida argumentos con `inspect.signature`, filtra parámetros y ejecuta la función Python real. | **Sobresaliente** | No simula con prompts. El backend intercepta el JSON, ejecuta la función local y devuelve el resultado real. |
| **IA genera intención estructurada (JSON/tool_calls)** | `app/llm/prompts.py` - SYSTEM_ROUTING_PROMPT instruye al modelo a devolver JSON estructurado con `tool_name` y `arguments`. En `main.py` línea 47-51 se intercepta la respuesta cruda y se muestra como JSON. | **Sobresaliente** | El sistema fuerza al modelo a generar JSON limpio. Incluye fallback ask_user. |
| **Backend intercepta y ejecuta función real** | `main.py` línea 54: `router.route_and_execute(raw_llm_response)` → `tool_router.py` línea 49-78 parsea JSON, selecciona función del registry y la ejecuta con argumentos filtrados. | **Sobresaliente** | Hay una intercepción real del JSON, no solo mostrar texto. |
| **Resultado regresa al modelo para respuesta final** | `main.py` líneas 76-91: el resultado de la función se inyecta en `SYNTHESIS_USER_TEMPLATE` y se envía al modelo para generar respuesta en español. | **Sobresaliente** | Flujo completo: usuario → LLM → JSON → backend → función → resultado → LLM → respuesta final. |
| **La IA realmente actúa vs solo responde texto** | El modelo genera JSON que dispara efectos reales: inserts en SQLite, cambios de estado, generación de archivos .txt en disco. | **Sobresaliente** | La ejecución de funciones produce cambios de estado reales en la DB y sistema de archivos. |
| **Entre 7 y 15 funciones** | 10 funciones registradas + 1 fallback (ask_user). Ver lista completa en sección 3. | **Sobresaliente** | Cumple exactamente el rango. 10 herramientas + 1 de diálogo. |
| **Precisión y extracción de parámetros** | `tool_router.py` línea 67-69: filtro dinámico con `inspect.signature` que solo pasa parámetros válidos a cada función. | **Competente** | El filtro de argumentos es robusto, pero depende de que el modelo genere JSON válido. Si el modelo alucina parámetros, se ignoran silenciosamente. |
| **Toma de decisiones: cuándo usar herramientas** | `prompts.py` incluye reglas: si faltan parámetros obligatorios, debe llamar `ask_user`. También distingue entre preguntas de conocimiento (RAG) vs acciones (Function Calling). | **En desarrollo** | Depende críticamente de un modelo de 1B de parámetros (llama3.2:1b). Modelos pequeños tienden a alucinar o ignorar instrucciones. No hay validación post-hoc de que la herramienta seleccionada sea correcta. |
| **Gestión de errores e intercepción** | `main.py` línea 93-94: try/except global. `tool_router.py` línea 80-83: try/except que captura errores de ejecución. `ollama_client.py` línea 21-22: captura errores de red. | **Competente** | Hay manejo de errores básico, pero errores como JSON mal formado del modelo pueden romper el flujo. No hay logs de errores persistentes. |
| **Modelo local y compatibilidad** | `config.py` línea 17: `llama3.2:1b`. No se usa el parámetro nativo `tools` de la API de Ollama. | **En desarrollo** | llama3.2:1b es muy pequeño para Function Calling confiable. No usa el API de tools nativo de Ollama (que permite definir tool schemas reales). La simulación es vía prompt. |
| **Relación con RAG** | `app/rag/` con ingest.py, retriever.py, knowledge_base.txt. ChromaDB funcional. `buscar_conocimiento_sistema` integra RAG como una herramienta más. | **Sobresaliente** | RAG y Function Calling están integrados: el modelo decide si usar RAG (preguntas de arquitectura) o funciones (acciones). |
| **Documentación y video** | `README.md` explica instalación y ejecución. No hay documento técnico ni diagrama de flujo. No hay capturas de video. | **En desarrollo** | README es funcional pero no explica el flujo de Function Calling ni incluye evidencias visuales. |

---

## 3. Lista de funciones disponibles para la IA

| Nombre de función | Descripción | Parámetros | Retorno | Type hints | Docstring | Cumple para FC |
|---|---|---|---|---|---|---|
| `crear_tramite` | Crea un nuevo trámite en SQLite con datos del solicitante | `nombre: str`, `tipo_tramite: str`, `curp: Optional[str]`, `rfc: Optional[str]`, `nss: Optional[str]` | `Dict[str, Any]` con `success`, `procedure_id`, `message` | Sí | No | Sí |
| `listar_tramites` | Lista trámites con filtro opcional por estado | `estado: Optional[str]`, `limite: int=10` | `Dict[str, Any]` con `success`, `count`, `data` | Sí | No | Sí |
| `cambiar_estado_tramite` | Cambia el estado de un trámite existente | `tramite_id: int`, `estado: str`, `observaciones: Optional[str]` | `Dict[str, Any]` con `success`, `procedure_id`, `new_status` | Sí | No | Sí |
| `validar_datos_tramite` | Valida que un trámite tenga CURP, RFC y NSS | `tramite_id: int` | `Dict[str, Any]` con `is_valid`, `missing_attributes` | Sí | No | Sí |
| `procesar_tramite_simulado` | Simula procesamiento automático; asigna completed o manual_review | `tramite_id: int` | `Dict[str, Any]` con `success`, `assigned_route` | Sí | No | Sí |
| `obtener_tramites_pendientes` | Obtiene cola de pendientes + revisión manual | `limite: int=10` | `Dict[str, Any]` con `pending_queue`, `manual_review_queue` | Sí | No | Sí |
| `obtener_tramites_fallidos` | Obtiene trámites en estado failed | `limite: int=10` | `Dict[str, Any]` con `failed_queue` | Sí | No | Sí |
| `generar_reporte_cierre` | Genera archivo .txt de cierre administrativo en disco | `limite: int=10` | `Dict[str, Any]` con `exported_file_path` | Sí | No | Sí |
| `generar_resumen_del_dia` | Calcula métricas agregadas del día desde SQLite | `ninguno` | `Dict[str, Any]` con `realtime_metrics` | Sí | No | Sí |
| `buscar_conocimiento_sistema` | Consulta RAG en ChromaDB sobre arquitectura del sistema | `pregunta: str` | `Dict[str, Any]` con `injected_context`, `telemetry_metrics` | Sí | No | Sí |
| `ask_user` (fallback) | Solicita datos faltantes al usuario | `missing: list`, `message: str` | N/A (flujo especial) | N/A | No | Sí |

**Total: 10 funciones locales + 1 fallback de diálogo = 11 entradas.** Cumple el rango (7-15).

**Observación:** Ninguna función tiene docstring. Todas tienen type hints completos. Esto es aceptable para un proyecto escolar pero mejorable para producción.

---

## 4. Flujo técnico de Function Calling

### Paso a paso:

1. **Usuario escribe una consulta** en la CLI (ej: "Crea un trámite para Juan Pérez de tipo acta de nacimiento")

2. **El sistema envía la consulta al modelo local** (`main.py` líneas 41-44) con el `SYSTEM_ROUTING_PROMPT` que instruye al modelo a devolver solo un JSON con `tool_name` y `arguments`.

3. **Ollama procesa y devuelve texto crudo** (`ollama_client.py` línea 20). El modelo genera algo como:
   ```json
   {"tool_name": "crear_tramite", "arguments": {"nombre": "Juan Pérez", "tipo_tramite": "acta_nacimiento"}}
   ```

4. **El backend intercepta el JSON** (`main.py` línea 50-51). Se muestra en pantalla con syntax highlighting.

5. **El `FunctionalToolRouter` procesa el JSON** (`tool_router.py` línea 49):
   - `clean_and_parse_json()` limpia markdown y parsea el JSON
   - Extrae `tool_name` y `arguments`
   - Si es `ask_user`, activa flujo de datos faltantes
   - Si no, busca la función en `tool_registry`

6. **Filtro de argumentos con `inspect.signature`** (`tool_router.py` líneas 67-69): Solo pasa los parámetros que la función realmente acepta, ignorando parámetros inventados o extras.

7. **Ejecución de la función real** (`tool_router.py` línea 72): `target_func(**filtered_args)` ejecuta la función Python con efectos secundarios reales (insert en SQLite, cambio de estado, escritura de archivo).

8. **Captura de métricas** (`tool_router.py` línea 71-76): Se mide latencia, estado de éxito/error, y parámetros faltantes.

9. **Si faltan parámetros**: se activa `ask_user` y el bucle continúa pidiendo más datos al usuario.

10. **Síntesis de respuesta final** (`main.py` líneas 77-91): El resultado real de la función se inyecta en `SYNTHESIS_USER_TEMPLATE` y se envía al modelo para que genere una respuesta en español amigable.

11. **Respuesta final al usuario** en consola con formato Rich.

---

## 5. Pruebas recomendadas

| # | Pregunta del usuario | Función esperada | Parámetros esperados | Resultado esperado | Qué error controlar |
|---|---|---|---|---|---|
| 1 | "Crea un trámite para María López de tipo licencia" | `crear_tramite` | `{"nombre": "María López", "tipo_tramite": "licencia"}` | `{"success": true, "procedure_id": 1}` | Error si faltan nombre o tipo |
| 2 | "Lista los trámites pendientes" | `obtener_tramites_pendientes` | `{"limite": 10}` | Lista de trámites con status pending/manual_review | Base de datos vacía |
| 3 | "Cambia el estado del trámite 1 a completado" | `cambiar_estado_tramite` | `{"tramite_id": 1, "estado": "completed"}` | `{"success": true, "new_status": "completed"}` | ID inexistente |
| 4 | "Valida el trámite 1" | `validar_datos_tramite` | `{"tramite_id": 1}` | `{"is_valid": true/false}` | Trámite no existe |
| 5 | "Procesa el trámite 1 automáticamente" | `procesar_tramite_simulado` | `{"tramite_id": 1}` | `{"assigned_route": "completed"}` | Sin CURP/RFC/NSS → manual_review |
| 6 | "Genera el reporte de cierre del día" | `generar_reporte_cierre` | `{"limite": 10}` | Archivo .txt creado en storage/reports/ | Base de datos vacía |
| 7 | "Dame el resumen del día" | `generar_resumen_del_dia` | `{}` | Métricas del día | Sin registros en DB |
| 8 | "¿Cómo funciona la máquina de estados del sistema?" | `buscar_conocimiento_sistema` | `{"pregunta": "¿Cómo funciona la máquina de estados?"}` | Contexto RAG con información de la knowledge base | ChromaDB no inicializada |
| 9 | "Crea un trámite" (sin datos) | `ask_user` | `{"missing": ["nombre", "tipo_tramite"]}` | Mensaje pidiendo datos faltantes | Modelo alucina valores |
| 10 | "Lista trámites fallidos" | `obtener_tramites_fallidos` | `{"limite": 10}` | Lista de trámites failed | Sin trámites fallidos |
| 11 | "Hola, ¿cómo estás?" (sin intención clara) | `ask_user` o error controlado | Mensaje de no entender | Respuesta pidiendo clarificar | Modelo inventa función |
| 12 | "Elimina el trámite 1" (función no existe) | Error controlado | N/A | Mensaje de herramienta no registrada | El modelo podría alucinar el nombre |

---

## 6. Problemas encontrados

### Críticos:
1. **Modelo muy pequeño para Function Calling**: llama3.2:1b tiene 1B parámetros. No es confiable para generar JSON estructurado consistentemente. Tiende a alucinar, ignorar instrucciones, o producir JSON inválido.
2. **No usa el API nativo de tools de Ollama**: La API de Ollama soporta el parámetro `tools` (igual que OpenAI) que permite definir tool schemas reales y obtiene `tool_calls` estructurados. El proyecto lo simula todo con prompts, lo que es menos robusto.
3. **Sin pruebas unitarias**: La carpeta `tests/` solo tiene `__init__.py`. No hay ni una sola prueba para validar el flujo de Function Calling.

### Importantes:
4. **Dependencia total del JSON del modelo**: Si el modelo devuelve texto que no es JSON válido, `clean_and_parse_json` puede fallar o parsear basura. No hay validación semántica post-parseo.
5. **El filtro de argumentos ignora silenciosamente**: Si el modelo pasa parámetros inválidos, `filtered_args` los descarta sin notificar. Esto puede causar comportamientos inesperados donde el usuario cree que se usó un parámetro que en realidad se descartó.
6. **No hay logging persistente**: Los errores solo se muestran en consola. No hay archivo de logs para diagnóstico posterior.
7. **Sin autenticación ni sesiones**: Cualquiera que ejecute el script tiene acceso total a la base de datos.

### Menores:
8. **Las funciones no tienen docstrings**: Aunque tienen type hints, la falta de docstrings reduce la documentación inline.
9. **`setup_project.sh` está desactualizado**: Contiene versiones antiguas de los archivos (por ejemplo, el `SYSTEM_ROUTING_PROMPT` en el script difiere del actual).
10. **La base de datos ChromaDB tiene datos precargados**: Hay un archivo `.bin` en chroma_db, pero no está claro si está sincronizado con el `knowledge_base.txt` actual.
11. **El reporte generado está en inglés**: El archivo `administrative_closure_*.txt` está en inglés, aunque el sistema es en español.

---

## 7. Mejoras recomendadas

### Urgente:
1. **Usar el API nativo de tools de Ollama**: Cambiar de simulación con prompts a usar el parámetro `tools` nativo de la API `/api/chat`. Esto garantiza que el modelo genere `tool_calls` estructurados reales.
2. **Agregar pruebas unitarias**: Mínimo 10 pruebas que validen cada herramienta, el parseo de JSON, el filtro de argumentos, y el flujo completo.
3. **Implementar validación semántica post-parseo**: Verificar que el `tool_name` existe y que los argumentos son del tipo correcto ANTES de ejecutar.
4. **Agregar logging persistente**: Escribir logs a un archivo con timestamps para diagnóstico.

### Importante:
5. **Subir a un modelo más grande**: Idealmente `llama3.2:3b` o `mistral:7b` para Function Calling confiable. El modelo de 1B es insuficiente.
6. **Documentar el flujo de Function Calling en README**: Incluir diagrama de flujo, ejemplos de JSON generado, y capturas de pantalla.
7. **Agregar manejo de errores granular**: Diferenciar entre error de parseo JSON, error de herramienta no encontrada, error de ejecución, y error de red.
8. **Notificar cuando se descartan parámetros**: Si `filtered_args` omite parámetros, mostrar un warning en consola.

### Opcional:
9. **Agregar una interfaz web básica** (Flask/FastAPI) para no depender solo de CLI.
10. **Internacionalizar el reporte de cierre** a español.
11. **Agregar confirmación antes de ejecutar acciones destructivas**: Preguntar "¿Estás seguro?" antes de cambiar estados o procesar.
12. **Separar configuraciones por entorno** (desarrollo, pruebas, producción) usando variables de entorno.

---

## 8. Valor funcional y posibilidad de venta

**Utilidad real:** El proyecto tiene utilidad real como demostración técnica de Function Calling con IA local. El concepto es válido: un asistente administrativo que entiende lenguaje natural y ejecuta acciones reales sobre una base de datos.

**¿Quién podría comprarlo/usarlo?**
- **Como prototipo (ahora mismo):** Estudiantes, profesores, desarrolladores aprendiendo Function Calling con Ollama. Podría presentarse como proyecto de titulación o portafolio.
- **Como herramienta interna:** Una pequeña oficina o despacho legal que quiera experimentar con IA local sin costo de APIs. Pero necesitaría mejoras significativas de UX y robustez.
- **Como producto comercial:** No está listo. Le falta: interfaz web, autenticación, logging, pruebas, documentación profesional, instalación automatizada, y un modelo de IA más grande.

**Funciones que le dan valor:**
- Operación 100% offline (privacidad de datos)
- Integración RAG + Function Calling en un solo flujo
- Intercepción real de JSON y ejecución de funciones Python
- Métricas de telemetría en tiempo real
- Generación de reportes físicos

**Qué le falta para ser vendible:**
- **Seguridad:** Autenticación, control de acceso, validación de entrada
- **Interfaz:** Web o GUI (la CLI es poco amigable para no técnicos)
- **Base de datos:** Migraciones, backups, conexión concurrente
- **Autenticación:** Múltiples usuarios y roles
- **Documentación:** Manual de usuario, guía de instalación, documentación técnica
- **Instalación:** Script de instalación con dependencias y verificación
- **Pruebas:** Suite de pruebas automatizadas
- **Manejo de errores:** Mucho más robusto, con logging y recuperación
- **Diseño:** Interfaz atractiva, no solo Rich en terminal

---

## 9. Conclusión final

**Calificación estimada: 7.5/10**

El proyecto cumple con la mayoría de los requisitos del tercer entregable. Implementa Function Calling de forma real: la IA genera JSON, el backend lo intercepta, ejecuta funciones Python con efectos reales en SQLite y sistema de archivos, y el resultado regresa al modelo para generar una respuesta final en lenguaje natural. Tiene 10 herramientas bien definidas, integración con RAG, y un flujo completo documentado en el código.

Sin embargo, tiene tres debilidades importantes que le impiden ser sobresaliente: (1) usa un modelo demasiado pequeño (1B) que no da confianza en la generación de JSON consistente, (2) simula Function Calling con prompts en lugar de usar el API nativo `tools` de Ollama, y (3) carece completamente de pruebas unitarias.

En mi opinión como revisor, está bien para entregar como proyecto escolar porque el concepto está claro y el flujo técnico es correcto. Se ve que el estudiante invirtió tiempo en organizar el código, separar responsabilidades (tools, services, rag, llm) y hacer que todo funcione junto. Pero si lo fuera a comprar alguien, no lo haría porque todavía es muy frágil: si el modelo se equivoca al generar el JSON, todo el sistema puede fallar.

Le recomendaría al estudiante que para la próxima entrega migre a usar el API de tools nativo de Ollama y suba a un modelo de al menos 7B. Con eso y unas pruebas unitarias, el proyecto sería competitivo.
