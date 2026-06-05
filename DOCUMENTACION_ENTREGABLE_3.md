# Documentación del Tercer Entregable: Function Calling con IA Local

## Gestor Inteligente de Trámites Locales

---

## 1. ¿Qué hace el proyecto?

Es un asistente administrativo que funciona completamente en local (sin internet)
y entiende lenguaje natural. Un operador administrativo puede decirle cosas como:

- *"Crea un trámite para María López de tipo licencia"*
- *"¿Cuántos trámites están pendientes?"*
- *"Cambia el estado del trámite 1 a completado"*
- *"Genera el reporte de cierre del día"*

El sistema **no solo responde texto**: detecta la intención, ejecuta funciones reales
sobre una base de datos SQLite, y devuelve el resultado al usuario.

---

## 2. ¿Qué es Function Calling?

Function Calling es la capacidad de un modelo de lenguaje para generar una estructura
de datos (JSON o tool_call) que el backend puede interceptar y usar para ejecutar
una función real del sistema.

En este proyecto, Function Calling se implementa de dos formas:

### Modo 1: Nativo (tools API de Ollama)

El modelo recibe la definición de las herramientas en el parámetro `tools` de la API
`/api/chat` de Ollama. El modelo devuelve `tool_calls` estructurados que contienen
el nombre de la función y los argumentos.

```
POST /api/chat
{
  "model": "llama3.2:1b",
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "crear_tramite",
        "description": "Crea un nuevo trámite...",
        "parameters": {
          "type": "object",
          "properties": {
            "nombre": {"type": "string"},
            "tipo_tramite": {"type": "string"}
          },
          "required": ["nombre", "tipo_tramite"]
        }
      }
    }
  ],
  "messages": [...]
}
```

Respuesta del modelo:
```json
{
  "message": {
    "tool_calls": [
      {
        "function": {
          "name": "crear_tramite",
          "arguments": "{\"nombre\": \"María López\", \"tipo_tramite\": \"licencia\"}"
        }
      }
    ]
  }
}
```

### Modo 2: Fallback por prompt JSON

Si el modo nativo falla (porque el modelo no soporta tools o hay error de conexión),
el sistema usa un prompt que instruye al modelo a generar JSON estructurado.

```
System prompt: "You are a precise JSON routing assistant.
Your ONLY job is to convert user queries into a single valid JSON object.
Tool schemas: ..."
```

---

## 3. Flujo completo: Usuario → JSON → Función → Respuesta

```
┌──────────┐     ┌──────────┐     ┌─────────────┐     ┌──────────────┐
│ Usuario  │────>│  Ollama  │────>│ JSON/tool   │────>│ Backend      │
│ "Crear   │     │  (IA     │     │ call generado│     │ Router       │
│  trámite"│     │   local) │     │ por el modelo│     │ intercepta   │
└──────────┘     └──────────┘     └─────────────┘     └──────┬───────┘
                                                              │
                                                              ▼
┌──────────┐     ┌──────────┐     ┌─────────────┐     ┌──────────────┐
│ Usuario  │<────│  Ollama  │<────│ Resultado    │<────│ Función      │
│ recibe   │     │ sintetiza│     │ real de la   │     │ Python       │
│ respuesta│     │ respuesta│     │ DB / sistema │     │ ejecutada    │
└──────────┘     └──────────┘     └─────────────┘     └──────────────┘
```

### Paso 1: Consulta del usuario

El usuario escribe un comando en lenguaje natural:
```
Admin Query ❯ Crea un trámite para María López de tipo licencia
```

### Paso 2: El modelo genera tool_call

Ollama recibe el mensaje del usuario + las definiciones de las herramientas.
El modelo devuelve (modo nativo):
```json
{
  "tool_calls": [{
    "function": {
      "name": "crear_tramite",
      "arguments": "{\"nombre\": \"María López\", \"tipo_tramite\": \"licencia\"}"
    }
  }]
}
```

O (modo fallback prompt):
```json
{
  "tool_name": "crear_tramite",
  "arguments": {
    "nombre": "María López",
    "tipo_tramite": "licencia"
  }
}
```

### Paso 3: El backend intercepta

`tool_router.py` recibe el texto crudo y lo procesa:
1. Limpia bloques ```json o texto extra
2. Parsea JSON
3. Valida que exista `tool_name` y `arguments`
4. Verifica que la herramienta esté registrada
5. Filtra argumentos válidos según la firma de la función
6. Detecta argumentos faltantes o extra

### Paso 4: Ejecución de la función local

El router ejecuta la función Python real:
```python
crear_tramite(nombre="María López", tipo_tramite="licencia")
```

Esta función inserta un registro en SQLite y devuelve:
```json
{
  "success": true,
  "procedure_id": 1,
  "message": "Trámite insertado en base de datos."
}
```

### Paso 5: Síntesis de la respuesta final

El resultado real se inyecta en un prompt de síntesis y se envía de vuelta
a Ollama para que genere una respuesta amigable en español:

> "✅ Trámite creado exitosamente. El ID asignado es 1. El trámite de María
> López para licencia ha sido registrado con estado pendiente."

---

## 4. Funciones disponibles para la IA

| # | Función | Parámetros obligatorios | ¿Qué hace? |
|---|---------|------------------------|------------|
| 1 | `crear_tramite` | nombre, tipo_tramite | Inserta un trámite en SQLite |
| 2 | `listar_tramites` | (ninguno) | Lista trámites con filtro opcional |
| 3 | `cambiar_estado_tramite` | tramite_id, estado | Cambia el estado de un trámite |
| 4 | `validar_datos_tramite` | tramite_id | Valida CURP, RFC, NSS |
| 5 | `procesar_tramite_simulado` | tramite_id | Pipeline automático de procesamiento |
| 6 | `obtener_tramites_pendientes` | (ninguno) | Cola de pendientes + revisión manual |
| 7 | `obtener_tramites_fallidos` | (ninguno) | Trámites en estado failed |
| 8 | `generar_reporte_cierre` | (ninguno) | Genera .txt de cierre administrativo |
| 9 | `generar_resumen_del_dia` | (ninguno) | Métricas agregadas del día |
| 10 | `buscar_conocimiento_sistema` | pregunta | Consulta RAG en ChromaDB |

Además, existe `ask_user` (fallback de diálogo) para cuando faltan datos.

---

## 5. Cómo ejecutar el proyecto

### Requisitos previos
```bash
# 1. Iniciar Ollama
sudo systemctl start ollama

# 2. Descargar modelos
ollama pull llama3.2:1b
ollama pull nomic-embed-text

# 3. Opcional: modelo mejor para FC
ollama pull llama3.2
export OLLAMA_MODEL=llama3.2
```

### Instalación
```bash
cd ~/Escritorio/python
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Opcional: ajustar configuración
```

### Ingestar RAG (solo primera vez)
```bash
python app/rag/ingest.py
```

### Iniciar el sistema
```bash
python app/main.py
```

---

## 6. Cómo ejecutar pruebas

### Pruebas unitarias
```bash
python -m pytest tests/ -v
```

Esto ejecuta las pruebas de:
- `test_tool_router.py`: Parseo JSON, validaciones, flujo completo
- `test_tools.py`: Cada herramienta individualmente

### Pruebas manuales
```bash
python probar_function_calling.py
```

Ejecuta 10 preguntas de prueba contra el sistema real (requiere Ollama).

### Ver logs
```bash
cat logs/fc_$(date +%Y%m%d).log
```

---

## 7. Evidencias para el video

Para acreditar el tercer entregable, se recomienda capturar en video o screenshots:

1. **Pantalla de inicio**: Mostrar el banner y el modo de Function Calling detectado.

2. **Creación de trámite**: Ingresar *"Crea un trámite para Juan Pérez de tipo acta de nacimiento con CURP ABC123"*
   - Mostrar el JSON/tool_call generado por el modelo
   - Mostrar la tabla de telemetría (herramienta, latencia, estado)
   - Mostrar la respuesta final en español

3. **Listar trámites**: *"Lista los trámites pendientes"*
   - Verificar que aparezca el trámite recién creado

4. **Cambiar estado**: *"Cambia el estado del trámite 1 a completado"*
   - Mostrar que el cambio se refleja en la BD

5. **Validar datos**: *"Valida el trámite 1"*
   - Mostrar campos faltantes (CURP, RFC, NSS)

6. **Procesamiento automático**: *"Procesa el trámite 1"*
   - Mostrar ruta asignada (manual_review por datos incompletos)

7. **Reporte de cierre**: *"Genera el reporte de cierre del día"*
   - Mostrar que se crea un archivo .txt en español

8. **Resumen del día**: *"Dame el resumen del día"*
   - Mostrar métricas agregadas

9. **Consulta RAG**: *"¿Cómo funciona la máquina de estados?"*
   - Mostrar que consulta ChromaDB y devuelve contexto

10. **Manejo de errores**:
    - *"Crea un trámite"* (sin datos) → debe pedir más información
    - *"Elimina el trámite 1"* → debe decir que la función no existe

11. **Pruebas unitarias**: Mostrar la ejecución de `python -m pytest tests/ -v`
    con todos los tests pasando.

12. **Logs**: Mostrar el contenido del archivo de log generado.

---

## 8. Limitación del modelo local (importante)

### Contexto del problema

Durante el desarrollo de este entregable se identificó una limitación crítica
relacionada con el tamaño del modelo de lenguaje utilizado para Function Calling.

### Modelo pequeño (llama3.2:1b)

`llama3.2:1b` es un modelo de solo 1.3B parámetros. Si bien es capaz de generar
JSON y tool_calls básicos, **falla frecuentemente** en los siguientes escenarios:

1. **Argumentos incompletos**: Omite parámetros requeridos (ej: solo devuelve
   `"nombre"` sin `"tipo_tramite"`).
2. **Formato híbrido**: Mezcla tool_call nativo con JSON suelto en el texto,
   dificultando el parseo.
3. **Tool incorrecta**: Selecciona la herramienta equivocada cuando hay muchas
   opciones (10 herramientas disponibles).
4. **Alucinación de nombres**: Crea tool_calls con nombres de funciones que
   no existen en el sistema.

Como consecuencia, el modo fallback `prompt` se activa con frecuencia, y aún así
el modelo puede devolver "ask_user" o `tool_name` incorrectos.

**Pasadas contra 1b**: aproximadamente 4 de 10 pruebas manuales pasan con 1b
en modo `nativo_tools`. El modo `prompt` suele ir peor porque el modelo debe
generar JSON desde el texto sin ayuda de la API tools.

### Modelo recomendado (llama3.2:3b)

`llama3.2:3b` (3B parámetros) mejora significativamente la fiabilidad:

- Genera `tool_calls` completos con todos los argumentos requeridos la mayoría
  de las veces.
- Rara vez alucina nombres de herramientas.
- El modo `nativo_tools` funciona correctamente de forma consistente.
- El fallback `prompt` se activa muy pocas veces.

**Pasadas contra 3b**: aproximadamente 6-9 de 10 pruebas manuales pasan con 3b
en modo `nativo_tools`, dependiendo de la variabilidad del modelo (confunde
herramientas semánticamente cercanas como "reporte" vs "resumen", y no siempre
detecta funciones inexistentes).

### Modelos aún mejores

Para producción se recomienda `qwen2.5:7b` o `mistral:7b`, que tienen soporte
nativo de tool calling de alta calidad. Sin embargo, `llama3.2:3b` ofrece el
mejor balance entre velocidad y confiabilidad para una demo o entorno controlado.

### Resumen comparativo

| Modelo | Tamaño | FC nativo | Fallback prompt | Recomendación |
|--------|--------|-----------|-----------------|---------------|
| llama3.2:1b | 1.3B | Inestable (4/10) | Frágil | Solo pruebas ligeras |
| llama3.2:3b | 3B | Estable (8-9/10) | Funcional | **Recomendado** |
| mistral:7b | 7B | Muy estable | Robusto | Producción |
| qwen2.5:7b | 7B | Excelente | Robusto | Producción |
---

## 9. Otras limitaciones actuales

- **Modo nativo tools**: Depende del soporte del modelo. Algunos modelos pequeños
  no generan tool_calls confiables.
- **Sin interfaz web**: Solo CLI (terminal).
- **Sin autenticación**: Cualquiera que ejecute el script tiene acceso total.
- **Datos ficticios**: Los trámites son simulados, no conectados a un sistema real.

---

## 10. Mejoras futuras

- Interfaz web con FastAPI/Flask
- Autenticación de usuarios y roles
- Conexión a bases de datos externas
- Sistema de colas con prioridades
- Reportes en PDF
- Pruebas de integración continua (CI/CD)
- Despliegue con Docker
