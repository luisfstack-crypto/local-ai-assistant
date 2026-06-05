Actúa como desarrollador senior especializado en Python, Ollama, Function Calling, RAG, SQLite, ChromaDB y asistentes locales. Necesito que corrijas y mejores este proyecto del **tercer entregable**, llamado **Gestor Inteligente de Trámites Locales**.

Ya se hizo una auditoría y se detectó que el proyecto funciona, pero tiene debilidades que pueden afectar la calificación: usa `llama3.2:1b`, no usa el API nativo de `tools` de Ollama, no tiene pruebas unitarias, las funciones no tienen docstrings, el manejo de JSON inválido puede fallar, no hay logs persistentes, el reporte de cierre está en inglés y falta documentación técnica del flujo de Function Calling.

No quiero que solo expliques qué hacer. Quiero que revises el código, modifiques los archivos necesarios y dejes el proyecto más sólido para entregar.

Objetivo general:
Mejorar el sistema para que el flujo de Function Calling sea más confiable, defendible y fácil de demostrar. El proyecto debe mostrar claramente este flujo:

usuario → modelo local → JSON/tool call → backend intercepta → función Python real → resultado → modelo → respuesta final.

Tareas obligatorias:

1. Revisar el flujo actual de Function Calling

   * Revisa estos archivos si existen:

     * `app/main.py`
     * `app/llm/ollama_client.py`
     * `app/llm/tool_router.py`
     * `app/llm/prompts.py`
     * `app/tools/tramite_tools.py`
     * `app/tools/validation_tools.py`
     * `app/tools/report_tools.py`
     * `app/services/tramite_service.py`
     * `app/services/report_service.py`
     * `app/models.py`
     * `app/database.py`
     * `app/config.py`
     * `app/rag/ingest.py`
     * `app/rag/retriever.py`
     * `app/rag/knowledge_base.txt`
   * Identifica cómo se genera el JSON.
   * Identifica cómo se intercepta el JSON.
   * Identifica cómo se ejecutan las funciones reales.
   * Identifica cómo se devuelve el resultado al modelo.
   * No elimines el flujo actual si funciona; mejóralo.

2. Implementar o preparar soporte para `tools` nativo de Ollama

   * Revisa si el proyecto solo usa prompts para simular Function Calling.
   * Si es posible, agrega soporte para el parámetro nativo `tools` usando la API `/api/chat` de Ollama.
   * Define tool schemas para cada función local.
   * Cada schema debe incluir:

     * nombre de la herramienta,
     * descripción,
     * parámetros,
     * tipos de parámetros,
     * campos requeridos.
   * Mantén el modo actual por prompt como fallback.
   * El sistema debe indicar en consola si está usando:

     * `modo nativo tools`,
     * o `modo fallback por JSON prompt`.
   * Si no se puede implementar `tools` nativo por limitación del modelo o versión de Ollama, documenta claramente esa limitación y fortalece el fallback por JSON.

3. Mejorar configuración del modelo

   * Revisa dónde se define el modelo, por ejemplo en `app/config.py`.
   * Permite configurar el modelo con variable de entorno:

     * `OLLAMA_MODEL`
   * Mantén `llama3.2:1b` como fallback.
   * Deja recomendado en `.env.example` usar un modelo más fuerte como:

     * `llama3.2:3b`
     * `qwen2.5-coder`
     * `mistral`
   * No descargues modelos automáticamente.
   * Agrega mensajes claros cuando Ollama no responda o el modelo no esté disponible.

4. Agregar docstrings a todas las funciones disponibles para la IA

   * Agrega docstrings en español a estas funciones si existen:

     * `crear_tramite`
     * `listar_tramites`
     * `cambiar_estado_tramite`
     * `validar_datos_tramite`
     * `procesar_tramite_simulado`
     * `obtener_tramites_pendientes`
     * `obtener_tramites_fallidos`
     * `generar_reporte_cierre`
     * `generar_resumen_del_dia`
     * `buscar_conocimiento_sistema`
     * `ask_user`
   * Mantén los type hints.
   * Cada docstring debe explicar:

     * qué hace,
     * qué parámetros recibe,
     * qué devuelve.
   * Esto es importante porque la rúbrica pide funciones tradicionales con type hints y descripción.

5. Mejorar validación de argumentos

   * Revisa `app/llm/tool_router.py`.
   * Mejora el uso de `inspect.signature`.
   * El router debe:

     * validar si la herramienta existe,
     * validar que `arguments` sea un diccionario,
     * detectar parámetros faltantes,
     * detectar parámetros extra,
     * validar tipos básicos: `str`, `int`, `float`, `bool`, `list`, `dict`,
     * no ejecutar una función si faltan argumentos obligatorios,
     * usar `ask_user` o devolver error controlado cuando falte información.
   * Si se descartan argumentos extra, debe mostrarse un warning y registrarse en logs.

6. Mejorar manejo de JSON inválido

   * Revisa `clean_and_parse_json`.
   * Debe manejar:

     * JSON dentro de bloques ```json,
     * texto antes o después del JSON,
     * respuestas vacías,
     * comillas raras,
     * `tool_name` faltante,
     * `arguments` faltante,
     * `arguments` que no sea diccionario,
     * herramienta inexistente.
   * Si el JSON no se puede leer, el sistema no debe romperse.
   * Debe devolver un error controlado y pedir al usuario reformular.

7. Agregar logging persistente

   * Crea carpeta `logs/` si no existe.
   * Usa el módulo `logging`.
   * Registra:

     * pregunta del usuario,
     * respuesta cruda del modelo,
     * tool seleccionada,
     * argumentos recibidos,
     * argumentos descartados,
     * función ejecutada,
     * resultado,
     * errores,
     * latencia.
   * No guardes datos sensibles innecesarios.
   * Agrega `logs/` a `.gitignore`.

8. Agregar pruebas unitarias con pytest

   * Crea o mejora la carpeta `tests/`.
   * Agrega mínimo:

     * `tests/test_tool_router.py`
     * `tests/test_tools.py`
   * Pruebas mínimas:

     * parseo correcto de JSON,
     * JSON inválido,
     * herramienta inexistente,
     * argumentos faltantes,
     * parámetros extra,
     * ejecución de `crear_tramite`,
     * ejecución de `listar_tramites`,
     * cambio de estado,
     * generación de reporte,
     * consulta RAG.
   * Usa base de datos temporal o de prueba si es posible.
   * No uses datos reales ni dependas de una base de producción.

9. Crear script de pruebas manuales para evidencia

   * Crea `probar_function_calling.py` o `scripts/probar_function_calling.py`.
   * Debe ejecutar varias preguntas y mostrar:

     * pregunta del usuario,
     * JSON/tool call generado,
     * función esperada,
     * función ejecutada,
     * resultado,
     * pasó/falló.
   * Incluye mínimo estas pruebas:

     * Crear trámite para María López de tipo licencia.
     * Listar trámites pendientes.
     * Cambiar estado del trámite 1 a completed.
     * Validar trámite 1.
     * Procesar trámite 1 automáticamente.
     * Generar reporte de cierre.
     * Dar resumen del día.
     * Preguntar cómo funciona la máquina de estados del sistema.
     * Crear trámite sin datos suficientes.
     * Pedir eliminar trámite aunque esa función no exista.

10. Corregir idioma del reporte de cierre

* Revisa `generar_reporte_cierre`.
* Si genera archivos en inglés, cámbialo a español.
* El reporte debe incluir:

  * fecha,
  * total de trámites,
  * estados,
  * observaciones,
  * cierre administrativo.
* El archivo generado debe tener texto claro en español.

11. Revisar y sincronizar RAG

* Revisa:

  * `app/rag/ingest.py`
  * `app/rag/retriever.py`
  * `app/rag/knowledge_base.txt`
* Verifica si ChromaDB está sincronizado con `knowledge_base.txt`.
* Si la base vectorial está vieja, indica cómo regenerarla.
* Agrega un script o comando claro para reingestar.
* Asegúrate de que `buscar_conocimiento_sistema` devuelva resultados claros.

12. Revisar `setup_project.sh`

* Verifica si está desactualizado.
* Si contiene versiones viejas del prompt o archivos, actualízalo.
* Evita que el setup sobrescriba archivos nuevos con versiones viejas.
* Si no conviene usarlo, deja una nota en README diciendo que no se recomienda usarlo o que fue actualizado.

13. Actualizar documentación

* Mejora `README.md`.
* Debe explicar:

  * qué hace el proyecto,
  * qué problema resuelve,
  * tecnologías usadas,
  * cómo instalar dependencias,
  * cómo iniciar Ollama,
  * cómo configurar el modelo,
  * cómo iniciar la base SQLite,
  * cómo generar o actualizar RAG,
  * cómo ejecutar el sistema,
  * cómo ejecutar pruebas unitarias,
  * cómo ejecutar pruebas manuales.
* Agrega una sección llamada:

  * `Flujo de Function Calling`
* Explica el flujo:

  * pregunta del usuario,
  * generación del JSON/tool call,
  * intercepción en backend,
  * ejecución de función local,
  * retorno del resultado,
  * síntesis final por el modelo.
* Agrega ejemplos reales de JSON.

14. Crear documento técnico del entregable

* Crea `DOCUMENTACION_ENTREGABLE_3.md`.
* Debe incluir:

  * descripción del proyecto,
  * justificación del uso de IA local,
  * lista de funciones disponibles para la IA,
  * tabla con nombre, descripción, parámetros, retorno, type hints y docstring,
  * explicación del flujo de Function Calling,
  * explicación de RAG si existe,
  * pruebas recomendadas,
  * evidencias para video,
  * limitaciones actuales,
  * mejoras futuras.
* Usa lenguaje claro, como estudiante universitario, pero con términos técnicos correctos.

15. Revisar seguridad básica

* Verifica que no haya credenciales reales.
* Crea o revisa `.env.example`.
* Asegúrate de que `.env` esté en `.gitignore`.
* Agrega a `.gitignore`:

  * `logs/`
  * bases de datos generadas si aplica,
  * ChromaDB generado si aplica,
  * archivos de reporte generados si no deben subirse.
* No borres el `.env` local.

16. Validación final

* Ejecuta o indica cómo ejecutar:

  * instalación de dependencias,
  * inicialización de base SQLite,
  * ingesta RAG,
  * ejecución normal del sistema,
  * pruebas manuales,
  * pruebas con pytest.
* Si no puedes ejecutar algo, explica por qué.

Restricciones importantes:

* No elimines funciones existentes.
* No cambies nombres de funciones si ya están registradas, salvo que actualices también el registry.
* No rompas la CLI actual.
* No inventes tecnologías que no existan en el proyecto.
* No hagas cambios destructivos en la base de datos real.
* Mantén el proyecto ejecutable localmente.
* Si implementas modo nativo `tools`, conserva el modo anterior como fallback.
* Si algo no se puede hacer porque falta información, dilo claramente.

Al final entrégame:

1. Resumen de cambios realizados.
2. Bugs corregidos.
3. Archivos modificados.
4. Archivos creados.
5. Pruebas agregadas.
6. Comandos para ejecutar el proyecto.
7. Comandos para ejecutar pruebas.
8. Qué capturas debo tomar para el video.
9. Texto corto para justificar que se corrigieron los errores del entregable 3.
10. Conclusión diciendo si el proyecto quedó en nivel:

* Sobresaliente,
* Competente,
* En desarrollo,
* Insuficiente.
