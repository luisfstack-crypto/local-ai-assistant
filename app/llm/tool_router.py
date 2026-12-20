import json
import re
import time
import inspect
from typing import Dict, Any, Tuple

from app.tools.tramite_tools import crear_tramite, listar_tramites, cambiar_estado_tramite
from app.tools.validation_tools import validar_datos_tramite, procesar_tramite_simulado
from app.tools.report_tools import obtener_tramites_pendientes, obtener_tramites_fallidos, generar_reporte_cierre, generar_resumen_del_dia, buscar_conocimiento_sistema
from app.logger import logger, log_error, log_warning
from app.llm.errors import OllamaError
from pydantic import TypeAdapter, Field
from typing import Annotated

class FunctionalToolRouter:
    def __init__(self):
        self.tool_registry = {
            "crear_tramite": crear_tramite,
            "listar_tramites": listar_tramites,
            "cambiar_estado_tramite": cambiar_estado_tramite,
            "validar_datos_tramite": validar_datos_tramite,
            "procesar_tramite_simulado": procesar_tramite_simulado,
            "obtener_tramites_pendientes": obtener_tramites_pendientes,
            "obtener_tramites_fallidos": obtener_tramites_fallidos,
            "generar_reporte_cierre": generar_reporte_cierre,
            "generar_resumen_del_dia": generar_resumen_del_dia,
            "buscar_conocimiento_sistema": buscar_conocimiento_sistema
        }

    def clean_and_parse_json(self, raw_text: str) -> Dict[str, Any]:
        if not raw_text or not raw_text.strip():
            raise ValueError("Respuesta vacía del modelo. No se recibió contenido.")

        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\n?", "", cleaned)
            cleaned = re.sub(r"\n?```$", "", cleaned)

        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(0)
        else:
            raise ValueError("No se encontró un objeto JSON válido ({...}) en la respuesta del modelo.")

        parsed = json.loads(cleaned)

        if not isinstance(parsed, dict):
            raise ValueError(f"El JSON parseado no es un diccionario: {type(parsed).__name__}")

        if "tool_name" not in parsed:
            raise ValueError("El JSON no contiene la clave 'tool_name'.")

        if not isinstance(parsed["tool_name"], str) or not parsed["tool_name"].strip():
            raise ValueError("'tool_name' debe ser un texto no vacío.")

        if "arguments" in parsed and not isinstance(parsed["arguments"], dict):
            log_warning("clean_and_parse_json", f"'arguments' no es dict, se ignora: {type(parsed['arguments']).__name__}")
            parsed["arguments"] = {}

        if "arguments" not in parsed:
            parsed["arguments"] = {}

        return parsed

    def route_and_execute(self, raw_llm_output: str, *, allow_mutations: bool = True) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        metrics = {
            "tool_selected": "none",
            "arguments_extracted": {},
            "arguments_discarded": [],
            "missing_required_args": [],
            "missing_parameters_flag": False,
            "execution_success": False,
            "latency_execution_ms": 0.0,
            "error_captured": "none",
            "mode_used": "prompt_json"
        }

        try:
            from app.llm.ollama_client import LocalOllamaClient
            metrics["mode_used"] = LocalOllamaClient.get_mode()

            parsed_json = self.clean_and_parse_json(raw_llm_output)
            tool_name = parsed_json.get("tool_name")
            args = parsed_json.get("arguments", {})

            metrics["tool_selected"] = tool_name
            metrics["arguments_extracted"] = args

            logger.info("Router received a tool selection")

            if tool_name == "ask_user":
                metrics["missing_parameters_flag"] = True
                metrics["execution_success"] = True
                return {"is_fallback": True, "payload": args}, metrics

            if tool_name == "error":
                raise ValueError(args.get("message", "Error de inferencia de Ollama."))

            if tool_name not in self.tool_registry:
                error_msg = f"La herramienta '{tool_name}' no está registrada en el backend."
                log_error("route_and_execute", error_msg)
                raise ValueError(error_msg)

            if not allow_mutations and tool_name in {
                "crear_tramite", "cambiar_estado_tramite",
                "procesar_tramite_simulado", "generar_reporte_cierre",
            }:
                metrics["confirmation_required"] = True
                metrics["missing_parameters_flag"] = True
                return {"is_fallback": True, "payload": {
                    "message": "This action requires explicit permission."
                }}, metrics

            target_func = self.tool_registry[tool_name]
            sig = inspect.signature(target_func)
            valid_keys = set(sig.parameters.keys())

            extra_keys = [k for k in args if k not in valid_keys]
            if extra_keys:
                log_warning("route_and_execute", f"Argumentos extra ignorados para {tool_name}: {extra_keys}")
                metrics["arguments_discarded"] = extra_keys

            filtered_args = {k: v for k, v in args.items() if k in valid_keys}

            required_params = [
                p.name for p in sig.parameters.values()
                if p.default is inspect.Parameter.empty and p.name != "self"
            ]
            missing_required = [p for p in required_params if p not in filtered_args or filtered_args[p] is None
                or (isinstance(filtered_args[p], str) and not filtered_args[p].strip())]
            if missing_required:
                metrics["missing_required_args"] = missing_required
                error_msg = f"Faltan argumentos obligatorios para {tool_name}: {missing_required}"
                log_error("route_and_execute", error_msg)
                return {
                    "is_fallback": True,
                    "payload": {
                        "missing": missing_required,
                        "message": f"Faltan datos obligatorios: {', '.join(missing_required)}. Por favor, proporciónalos."
                    }
                }, metrics

            # Restrict model-controlled sizes and types before invoking an allowlisted tool.
            for key, value in filtered_args.items():
                if value is None and sig.parameters[key].default is None:
                    continue
                if key in {"limite", "tramite_id"}:
                    bound = 100 if key == "limite" else 2**63 - 1
                    filtered_args[key] = TypeAdapter(
                        Annotated[int, Field(strict=True, ge=1, le=bound)]
                    ).validate_python(value)
                else:
                    filtered_args[key] = TypeAdapter(
                        Annotated[str, Field(min_length=1, max_length=4000)]
                    ).validate_python(value)

            start_time = time.perf_counter()
            execution_outcome = target_func(**filtered_args)
            latency = (time.perf_counter() - start_time) * 1000

            metrics["latency_execution_ms"] = round(latency, 2)
            metrics["execution_success"] = execution_outcome.get("success", True)
            if not metrics["execution_success"]:
                metrics["error_captured"] = execution_outcome.get("error", "Error de ejecución")
                return {"is_fallback": False, "error_state": True, "payload": execution_outcome}, metrics

            logger.info(f"Ejecución exitosa: {tool_name} en {latency:.2f}ms")

            return {"is_fallback": False, "payload": execution_outcome}, metrics

        except OllamaError as e:
            metrics["error_captured"] = str(e)
            metrics["upstream_status"] = e.status_code
            return {"error_state": True, "payload": {"error": str(e)}}, metrics

        except json.JSONDecodeError as e:
            metrics["execution_success"] = False
            metrics["error_captured"] = f"Error de parseo JSON: {str(e)}"
            log_error("route_and_execute (JSONDecodeError)", str(e))
            return {"is_fallback": True, "error_state": True, "payload": {"error": f"El modelo generó JSON inválido: {str(e)}"}}, metrics

        except ValueError as e:
            metrics["execution_success"] = False
            metrics["error_captured"] = str(e)
            log_error("route_and_execute (ValueError)", str(e))
            return {"is_fallback": True, "error_state": True, "payload": {"error": str(e)}}, metrics

        except Exception as e:
            metrics["execution_success"] = False
            metrics["error_captured"] = str(e)
            log_error("route_and_execute", str(e))
            return {"is_fallback": False, "error_state": True, "payload": {"error": str(e)}}, metrics
