#!/usr/bin/env python3
"""
Script de pruebas manuales para verificar el funcionamiento del sistema
de Function Calling del Gestor Inteligente de Trámites.

Uso:
    python probar_function_calling.py

Para probar modos específicos:
    FC_MODE=auto python probar_function_calling.py
    FC_MODE=prompt python probar_function_calling.py
    FC_MODE=nativo_tools python probar_function_calling.py

Requiere:
    - Ollama corriendo (http://localhost:11434)
    - Modelo descargado
    - Base de datos SQLite inicializada
    - ChromaDB poblada (ejecutar: python app/rag/ingest.py)
"""

import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.syntax import Syntax

from app.config import OLLAMA_MODEL
from app.database import initialize_database
from app.llm.ollama_client import LocalOllamaClient, _small_model_warning
from app.llm.prompts import SYSTEM_ROUTING_PROMPT
from app.llm.tool_router import FunctionalToolRouter
from app.logger import logger

console = Console()
router = FunctionalToolRouter()


def probar(pregunta: str, herramienta_esperada: str, descripcion: str) -> dict:
    console.print(Panel(f"[bold cyan]{descripcion}[/bold cyan]\n[white]{pregunta}[/white]",
                        title=f"Prueba", border_style="cyan"))

    messages = [
        {"role": "system", "content": SYSTEM_ROUTING_PROMPT},
        {"role": "user", "content": pregunta}
    ]

    try:
        raw = LocalOllamaClient.prompt_inference(messages, options={"temperature": 0.0})
        mode = LocalOllamaClient.get_mode()

        console.print(Panel(
            f"[bold yellow]Modo:[/bold yellow] {mode}\n[bold white]Respuesta:[/bold white]\n{raw}",
            title="Respuesta del modelo", border_style="blue"
        ))

        result, metrics = router.route_and_execute(raw)

        t = Table(show_header=True)
        t.add_column("Métrica", style="cyan")
        t.add_column("Valor", style="white")
        t.add_row("Modo FC", str(metrics.get("mode_used", mode)))
        t.add_row("Herramienta esperada", herramienta_esperada)
        t.add_row("Herramienta detectada", str(metrics["tool_selected"]))
        t.add_row("Args extraídos", str(metrics["arguments_extracted"]))
        t.add_row("Estado", "[green]OK[/green]" if metrics["execution_success"] else "[red]FAIL[/red]")
        t.add_row("Error", str(metrics["error_captured"]))
        console.print(t)

        paso = _evaluate_pass_fail(herramienta_esperada, metrics, result)
        console.print(f"[bold]Resultado: {paso}[/bold]\n")

        return {
            "pregunta": pregunta, "esperada": herramienta_esperada,
            "obtenida": metrics["tool_selected"], "modo": mode,
            "exito": metrics["execution_success"], "metrics": metrics,
            "raw": raw, "paso": "PASÓ" in paso
        }

    except Exception as e:
        console.print(f"[bold red]ERROR: {e}[/bold red]\n")
        return {"pregunta": pregunta, "esperada": herramienta_esperada,
                "obtenida": "error", "exito": False, "paso": False,
                "error": str(e), "modo": LocalOllamaClient.get_mode()}


def _evaluate_pass_fail(esperada: str, metrics: dict, result: dict) -> str:
    tool = metrics["tool_selected"]
    exito = metrics["execution_success"]

    # Caso: función inexistente → debe detectar error
    if esperada == "error":
        if not exito and (tool in ("none", "error") or tool not in router.tool_registry):
            return "[green]PASÓ[/green] (error detectado correctamente)"
        return "[red]FALLÓ[/red] (debía rechazar la función inexistente)"

    # Caso: debe pedir más datos
    if esperada == "ask_user":
        if metrics.get("missing_parameters_flag"):
            return "[green]PASÓ[/green] (ask_user activado, pidió datos)"
        if exito and tool == esperada:
            return "[green]PASÓ[/green]"
        if metrics.get("missing_required_args"):
            return "[green]PASÓ[/green] (router detectó args faltantes)"
        return "[red]FALLÓ[/red] (debía pedir datos, pero inventó valores)"

    # Caso general: debe ejecutar la herramienta esperada
    if exito and tool == esperada:
        return "[green]PASÓ[/green]"

    # Si ejecutó una herramienta diferente pero correcta (ej: router eligió bien aunque modelo dijo otra)
    if exito and tool != "none":
        return f"[yellow]PARCIAL[/yellow] (se esperaba {esperada}, se ejecutó {tool})"

    return "[red]FALLÓ[/red]"


def main():
    initialize_database()
    _small_model_warning()
    mode = LocalOllamaClient.get_mode()

    console.print(Panel.fit(
        "[bold green]PRUEBAS MANUALES DE FUNCTION CALLING[/bold green]\n"
        f"[cyan]Modo FC: {mode}  |  Modelo activo: {OLLAMA_MODEL}[/cyan]\n"
        "Se ejecutarán 10 pruebas contra el sistema real (Ollama).",
        border_style="green"
    ))

    pruebas = [
        ("Crea un trámite para María López de tipo licencia",
         "crear_tramite",
         "1. Crear trámite para María López"),
        ("Lista los trámites pendientes",
         "obtener_tramites_pendientes",
         "2. Listar trámites pendientes"),
        ("Cambia el estado del trámite 1 a completed",
         "cambiar_estado_tramite",
         "3. Cambiar estado del trámite 1"),
        ("Valida el trámite 1",
         "validar_datos_tramite",
         "4. Validar datos del trámite 1"),
        ("Procesa el trámite 1 automáticamente",
         "procesar_tramite_simulado",
         "5. Procesar trámite 1 automáticamente"),
        ("Genera el reporte de cierre del día",
         "generar_reporte_cierre",
         "6. Generar reporte de cierre"),
        ("Dame el resumen del día",
         "generar_resumen_del_dia",
         "7. Resumen del día"),
        ("¿Cómo funciona la máquina de estados del sistema?",
         "buscar_conocimiento_sistema",
         "8. Consultar RAG: máquina de estados"),
        ("Crea un trámite",
         "ask_user",
         "9. Crear trámite sin datos (debe pedir más info)"),
        ("Elimina el trámite 1",
         "error",
         "10. Función inexistente (debe detectar error)")
    ]

    resultados = []
    for pregunta, herramienta, desc in pruebas:
        r = probar(pregunta, herramienta, desc)
        resultados.append(r)

    console.print(Panel.fit("[bold]RESUMEN FINAL DE PRUEBAS[/bold]", border_style="green"))
    resumen = Table(show_header=True)
    resumen.add_column("#", style="cyan")
    resumen.add_column("Prueba", style="white")
    resumen.add_column("Modo", style="magenta")
    resumen.add_column("Esperada", style="blue")
    resumen.add_column("Obtenida", style="yellow")
    resumen.add_column("Resultado", style="bold")

    pasaron = 0
    fallaron = 0
    parciales = 0
    for i, r in enumerate(resultados, 1):
        if r["paso"]:
            pasaron += 1
        else:
            fallaron += 1
        label = r.get("modo", "?")
        resumen.add_row(
            str(i), r["pregunta"][:35] + "...",
            label, r["esperada"], r["obtenida"],
            "[green]PASÓ[/green]" if r["paso"] else "[red]FALLÓ[/red]"
        )

    console.print(resumen)
    console.print(f"\n[bold]Total: {pasaron} pasaron, {fallaron} fallaron[/bold]")
    console.print(f"\n[cyan]Revisa los logs en la carpeta logs/ para más detalle.[/cyan]")


if __name__ == "__main__":
    main()
