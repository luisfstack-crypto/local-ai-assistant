import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from app.database import initialize_database
from app.llm.ollama_client import LocalOllamaClient
from app.llm.prompts import SYSTEM_ROUTING_PROMPT, SYNTHESIS_SYSTEM_PROMPT, SYNTHESIS_USER_TEMPLATE
from app.llm.tool_router import FunctionalToolRouter

console = Console()

def main_orchestrator_loop() -> None:

    initialize_database()
    router = FunctionalToolRouter()
    
    console.print(Panel.fit(
        "[bold green]GESTOR INTELIGENTE DE TRÁMITES LOCALES[/bold green]\n"
        "[cyan]Linux Mint Runtime - Offline RAG + Strict Function Calling Activado[/cyan]\n"
        "Escribe '[bold red]exit[/bold red]' o '[bold red]quit[/bold red]' para terminar el programa.",
        title="Estado de Inicialización del Sistema", border_style="green"
    ))

    while True:
        try:
            # Captura la entrada del usuario en consola
            user_input = console.input("\n[bold magenta]Admin Query ❯ [/bold magenta]").strip()
            if not user_input:
                continue
            if user_input.lower() in ['exit', 'quit']:
                console.print("[yellow]Apagando conductos de orquestación local. Adiós.[/yellow]")
                break
                
            # 1. Enviar historial de mensajes para clasificar la intención del usuario
            messages = [
                {"role": "system", "content": SYSTEM_ROUTING_PROMPT},
                {"role": "user", "content": user_input}
            ]
            
            with console.status("[bold yellow]Iniciando inferencia en Ollama Local...[/bold yellow]"):
                raw_llm_response = LocalOllamaClient.prompt_inference(messages, options={"temperature": 0.0})
            
            # Imprime el bloque JSON generado por el modelo local e interceptado por nuestro backend
            json_syntax = Syntax(raw_llm_response, "json", theme="monokai", line_numbers=True)
            console.print(Panel(json_syntax, title="[Paso 1] JSON Interceptado por el Backend", border_style="cyan"))
            
            # 2. Interceptar el JSON, validar firmas de parámetros y ejecutar la función local
            execution_payload, metrics = router.route_and_execute(raw_llm_response)
            
            # Generar tabla visual de métricas del backend en tiempo real
            metrics_table = Table(title="Telemetría de Ejecución Local", show_header=True)
            metrics_table.add_column("Métrica Target", style="cyan")
            metrics_table.add_column("Registro Técnico", style="white")
            metrics_table.add_row("Herramienta Detectada", str(metrics["tool_selected"]))
            metrics_table.add_row("Estatus de Operación", "[green]Exitosa[/green]" if metrics["execution_success"] else "[red]Fallida[/red]")
            metrics_table.add_row("Latencia del Proceso", f"{metrics['latency_execution_ms']} ms")
            metrics_table.add_row("Faltaron Parámetros", "Sí" if metrics["missing_parameters_flag"] else "No")
            metrics_table.add_row("Error Capturado", str(metrics["error_captured"]))
            console.print(metrics_table)
            
            # 3. Flujo alternativo ask_user si el LLM detecta que faltan datos obligatorios
            if metrics["missing_parameters_flag"]:
                console.print(Panel(
                    f"[bold yellow]Acción Requerida:[/bold yellow] {execution_payload['payload'].get('message')}", 
                    title="Flujo ask_user Activado", 
                    border_style="yellow"
                ))
                continue
                
            # 4. Sintetizar la explicación final al operador usando el resultado real del backend
            synthesis_user_prompt = SYNTHESIS_USER_TEMPLATE.format(
                user_input=user_input,
                tool_name=metrics["tool_selected"],
                tool_result=str(execution_payload["payload"])
            )
            
            synthesis_messages = [
                {"role": "system", "content": SYNTHESIS_SYSTEM_PROMPT},
                {"role": "user", "content": synthesis_user_prompt}
            ]
            
            with console.status("[bold green]Sintetizando explicación en Español...[/bold green]"):
                final_conversational_output = LocalOllamaClient.prompt_inference(synthesis_messages)
                
            console.print(Panel(final_conversational_output, title="Respuesta Final Consolidada", border_style="green"))
            
        except Exception as system_exception:
            console.print(f"[bold red]Excepción crítica capturada en tiempo de ejecución: {str(system_exception)}[/bold red]")

if __name__ == "__main__":
    main_orchestrator_loop()
