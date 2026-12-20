import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from app.database import initialize_database
from app.llm.ollama_client import LocalOllamaClient, _small_model_warning
from app.llm.prompts import SYSTEM_ROUTING_PROMPT, SYNTHESIS_SYSTEM_PROMPT, SYNTHESIS_USER_TEMPLATE
from app.llm.tool_router import FunctionalToolRouter
from app.logger import logger, log_user_query

console = Console()

def show_mode_info() -> None:
    mode = LocalOllamaClient.get_mode()
    if mode == "nativo_tools":
        color, label = "green", "Tools nativo"
    elif mode == "nativo_tools_sin_call":
        color, label = "yellow", "Tools nativo (sin tool_call)"
    elif mode == "prompt_json":
        color, label = "cyan", "Fallback por prompt JSON"
    else:
        color, label = "white", "Pendiente de inferencia"
    console.print(f"[bold {color}]Modo Function Calling: {label}[/bold {color}]")

def main_orchestrator_loop() -> None:
    initialize_database()
    router = FunctionalToolRouter()

    console.print(Panel.fit(
        "[bold green]GESTOR INTELIGENTE DE TRÁMITES LOCALES[/bold green]\n"
        "[cyan]Sistema offline con RAG + Function Calling (Ollama)[/cyan]\n"
        "Escribe '[bold red]exit[/bold red]' o '[bold red]quit[/bold red]' para terminar.",
        title="Inicialización del Sistema", border_style="green"
    ))
    show_mode_info()
    _small_model_warning()

    while True:
        try:
            user_input = console.input("\n[bold magenta]Admin Query ❯ [/bold magenta]").strip()
            if not user_input:
                continue
            if user_input.lower() in ['exit', 'quit']:
                console.print("[yellow]Sistema detenido. Adiós.[/yellow]")
                break

            log_user_query(user_input)

            messages = [
                {"role": "system", "content": SYSTEM_ROUTING_PROMPT},
                {"role": "user", "content": user_input}
            ]

            with console.status("[bold yellow]Consultando a Ollama...[/bold yellow]"):
                raw_llm_response = LocalOllamaClient.prompt_inference(messages, options={"temperature": 0.0})

            show_mode_info()

            json_syntax = Syntax(raw_llm_response, "json", theme="monokai", line_numbers=True)
            console.print(Panel(json_syntax, title="[Paso 1] Respuesta cruda del modelo", border_style="cyan"))

            execution_payload, metrics = router.route_and_execute(raw_llm_response)

            metrics_table = Table(title="Telemetría de Ejecución", show_header=True)
            metrics_table.add_column("Métrica", style="cyan")
            metrics_table.add_column("Valor", style="white")
            metrics_table.add_row("Herramienta", str(metrics["tool_selected"]))
            metrics_table.add_row("Modo FC", str(metrics["mode_used"]))
            metrics_table.add_row("Estado", "[green]Exitosa[/green]" if metrics["execution_success"] else "[red]Fallida[/red]")
            metrics_table.add_row("Latencia", f"{metrics['latency_execution_ms']} ms")
            metrics_table.add_row("Args extra ignorados", str(metrics.get("arguments_discarded", [])) or "ninguno")
            metrics_table.add_row("Args faltantes", str(metrics.get("missing_required_args", [])) or "ninguno")
            metrics_table.add_row("Error", str(metrics["error_captured"]))
            console.print(metrics_table)

            if metrics["missing_parameters_flag"] or metrics.get("missing_required_args"):
                console.print(Panel(
                    f"[bold yellow]{execution_payload['payload'].get('message')}[/bold yellow]",
                    title="Se requieren más datos", border_style="yellow"
                ))
                continue

            if not metrics["execution_success"]:
                console.print(Panel(
                    f"[bold red]Error: {metrics['error_captured']}[/bold red]",
                    title="Error en ejecución", border_style="red"
                ))
                continue

            synthesis_user_prompt = SYNTHESIS_USER_TEMPLATE.format(
                user_input=user_input,
                tool_name=metrics["tool_selected"],
                tool_result=str(execution_payload["payload"])
            )

            synthesis_messages = [
                {"role": "system", "content": SYNTHESIS_SYSTEM_PROMPT},
                {"role": "user", "content": synthesis_user_prompt}
            ]

            with console.status("[bold green]Generando respuesta final..."):
                final_output = LocalOllamaClient.prompt_inference(synthesis_messages, routing=False)

            console.print(Panel(final_output, title="Respuesta Final", border_style="green"))

        except (EOFError, KeyboardInterrupt):
            console.print("\n[yellow]Sistema detenido. Adiós.[/yellow]")
            break
        except Exception as system_exception:
            console.print(f"[bold red]Error crítico: {str(system_exception)}[/bold red]")
            logger.error(f"Error crítico en main: {system_exception}")

if __name__ == "__main__":
    main_orchestrator_loop()
