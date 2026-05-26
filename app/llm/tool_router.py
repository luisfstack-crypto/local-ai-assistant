import json
import re
import time
import inspect
from typing import Dict, Any, Tuple

from app.tools.tramite_tools import crear_tramite, listar_tramites, cambiar_estado_tramite
from app.tools.validation_tools import validar_datos_tramite, procesar_tramite_simulado
from app.tools.report_tools import obtener_tramites_pendientes, obtener_tramites_fallidos, generar_reporte_cierre, generar_resumen_del_dia, buscar_conocimiento_sistema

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
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\n?", "", cleaned)
            cleaned = re.sub(r"\n?```$", "", cleaned)
        
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(0)
            
        return json.loads(cleaned)

    def route_and_execute(self, raw_llm_output: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        metrics = {
            "tool_selected": "none",
            "arguments_extracted": {},
            "missing_parameters_flag": False,
            "execution_success": False,
            "latency_execution_ms": 0.0,
            "error_captured": "none"
        }
        
        try:
            parsed_json = self.clean_and_parse_json(raw_llm_output)
            tool_name = parsed_json.get("tool_name")
            args = parsed_json.get("arguments", {})
            
            metrics["tool_selected"] = tool_name
            metrics["arguments_extracted"] = args
            
            if tool_name == "ask_user":
                metrics["missing_parameters_flag"] = True
                metrics["execution_success"] = True
                return {"is_fallback": True, "payload": args}, metrics
                
            if tool_name not in self.tool_registry:
                raise ValueError(f"La herramienta '{tool_name}' no se encuentra registrada en el backend.")
                
            target_func = self.tool_registry[tool_name]
            
            # Filtro Dinámico de Argumentos (Escudo de Parámetros) usando inspect
            sig = inspect.signature(target_func)
            valid_keys = set(sig.parameters.keys())
            filtered_args = {k: v for k, v in args.items() if k in valid_keys}
            
            start_time = time.perf_counter()
            execution_outcome = target_func(**filtered_args)
            latency = (time.perf_counter() - start_time) * 1000
            
            metrics["latency_execution_ms"] = round(latency, 2)
            metrics["execution_success"] = True
            
            return {"is_fallback": False, "payload": execution_outcome}, metrics
            
        except Exception as e:
            metrics["execution_success"] = False
            metrics["error_captured"] = str(e)
            return {"is_fallback": False, "error_state": True, "payload": {"error": str(e)}}, metrics
