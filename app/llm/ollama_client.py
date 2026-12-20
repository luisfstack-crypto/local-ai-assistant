import json
from contextvars import ContextVar
import requests
from typing import Dict, Any, List, Optional
from app.config import OLLAMA_BASE_URL, OLLAMA_MODEL, FC_MODE, OLLAMA_CHAT_TIMEOUT, OLLAMA_DISCOVERY_TIMEOUT
from app.llm.errors import OllamaError
from app.logger import logger

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "crear_tramite",
            "description": "Crea un nuevo trámite administrativo en la base de datos",
            "parameters": {
                "type": "object",
                "properties": {
                    "nombre": {"type": "string", "description": "Nombre del solicitante"},
                    "tipo_tramite": {"type": "string", "description": "Tipo de trámite (licencia, acta_nacimiento, etc)"},
                    "curp": {"type": "string", "description": "CURP del solicitante (opcional)"},
                    "rfc": {"type": "string", "description": "RFC del solicitante (opcional)"},
                    "nss": {"type": "string", "description": "NSS del solicitante (opcional)"}
                },
                "required": ["nombre", "tipo_tramite"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "listar_tramites",
            "description": "Lista trámites registrados, opcionalmente filtrados por estado",
            "parameters": {
                "type": "object",
                "properties": {
                    "estado": {"type": "string", "description": "Filtrar por estado (pending, completed, etc)"},
                    "limite": {"type": "integer", "description": "Cantidad máxima de resultados"}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "cambiar_estado_tramite",
            "description": "Cambia el estado de un trámite existente",
            "parameters": {
                "type": "object",
                "properties": {
                    "tramite_id": {"type": "integer", "description": "ID del trámite"},
                    "estado": {"type": "string", "description": "Nuevo estado: pending, processing, completed, rejected, manual_review, failed"},
                    "observaciones": {"type": "string", "description": "Comentarios opcionales sobre el cambio"}
                },
                "required": ["tramite_id", "estado"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "validar_datos_tramite",
            "description": "Valida que un trámite tenga CURP, RFC y NSS completos",
            "parameters": {
                "type": "object",
                "properties": {
                    "tramite_id": {"type": "integer", "description": "ID del trámite a validar"}
                },
                "required": ["tramite_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "procesar_tramite_simulado",
            "description": "Ejecuta el pipeline de procesamiento automático de un trámite",
            "parameters": {
                "type": "object",
                "properties": {
                    "tramite_id": {"type": "integer", "description": "ID del trámite a procesar"}
                },
                "required": ["tramite_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "obtener_tramites_pendientes",
            "description": "Obtiene la cola de trámites pendientes y en revisión manual",
            "parameters": {
                "type": "object",
                "properties": {
                    "limite": {"type": "integer", "description": "Cantidad máxima de resultados"}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "obtener_tramites_fallidos",
            "description": "Obtiene la cola de trámites en estado failed",
            "parameters": {
                "type": "object",
                "properties": {
                    "limite": {"type": "integer", "description": "Cantidad máxima de resultados"}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generar_reporte_cierre",
            "description": "Genera un archivo .txt con el reporte de cierre administrativo",
            "parameters": {
                "type": "object",
                "properties": {
                    "limite": {"type": "integer", "description": "Cantidad máxima de registros a incluir"}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generar_resumen_del_dia",
            "description": "Calcula y devuelve métricas agregadas del día",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "buscar_conocimiento_sistema",
            "description": "Consulta la base de conocimiento RAG sobre arquitectura, estados y políticas del sistema",
            "parameters": {
                "type": "object",
                "properties": {
                    "pregunta": {"type": "string", "description": "Pregunta del usuario sobre el sistema"}
                },
                "required": ["pregunta"]
            }
        }
    }
]


def _small_model_warning() -> None:
    small_models = ["llama3.2:1b", "phi:2.7b", "tinyllama", "qwen2.5:0.5b"]
    for sm in small_models:
        if sm in OLLAMA_MODEL.lower():
            logger.warning(
                f"Modelo pequeño detectado: {OLLAMA_MODEL}. "
                "Puede fallar en extracción de argumentos. "
                "Se recomienda llama3.2:3b, mistral:7b o qwen2.5:7b."
            )
            print(
                f"\n⚠️  Modelo pequeño detectado: {OLLAMA_MODEL}\n"
                f"   Puede fallar en extracción de argumentos.\n"
                f"   Se recomienda: OLLAMA_MODEL=llama3.2:3b\n"
            )
            break


def _build_tools_messages(original_messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Reemplaza el system prompt por SYSTEM_TOOLS_PROMPT para modo nativo tools.
    El prompt de ruteo JSON solo debe usarse en modo fallback."""
    from app.llm.prompts import SYSTEM_TOOLS_PROMPT
    result = [{"role": "system", "content": SYSTEM_TOOLS_PROMPT}]
    for m in original_messages:
        if m["role"] != "system":
            result.append(m)
    return result


class LocalOllamaClient:
    _mode_used = ContextVar("ollama_mode", default="unknown")

    @staticmethod
    def get_mode() -> str:
        return LocalOllamaClient._mode_used.get()

    @staticmethod
    def prompt_inference(messages: List[Dict[str, str]], options: Optional[Dict[str, Any]] = None, *, routing: bool = True) -> str:
        url = f"{OLLAMA_BASE_URL}/api/chat"
        payload = {
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": False
        }
        if options:
            payload["options"] = options

        logger.info(f"Usando modelo: {OLLAMA_MODEL}")
        use_tools = routing and FC_MODE.lower() in ("auto", "nativo_tools")

        if use_tools:
            try:
                tools_messages = _build_tools_messages(messages)
                tools_payload = {**payload, "messages": tools_messages, "tools": TOOL_SCHEMAS}
                response = requests.post(url, json=tools_payload, timeout=OLLAMA_CHAT_TIMEOUT)
                response.raise_for_status()
                data = response.json()
                msg = data.get("message", {})

                if "tool_calls" in msg and msg["tool_calls"]:
                    LocalOllamaClient._mode_used.set("nativo_tools")
                    logger.info("Modo nativo tools activado - tool_calls recibido")
                    tool_call = msg["tool_calls"][0]
                    func_info = tool_call.get("function", {})
                    tool_name = func_info.get("name", "unknown")
                    try:
                        args_raw = func_info.get("arguments", "{}")
                        if isinstance(args_raw, str):
                            args_dict = json.loads(args_raw)
                        elif isinstance(args_raw, dict) and "object" in args_raw:
                            nested = args_raw["object"]
                            if isinstance(nested, str):
                                args_dict = json.loads(nested)
                            else:
                                args_dict = nested
                        else:
                            args_dict = args_raw
                    except (json.JSONDecodeError, TypeError):
                        args_dict = {}
                    return json.dumps({"tool_name": tool_name, "arguments": args_dict}, ensure_ascii=False)

                if msg.get("content"):
                    LocalOllamaClient._mode_used.set("nativo_tools_sin_call")
                    logger.info("Modo nativo tools - respuesta textual (sin tool_call)")
                    # A native reply can be a clarification; the JSON prompt
                    # normalizes it to a registered tool or ask_user.
                    logger.info("Normalizando respuesta con el prompt JSON")
                else:
                    logger.warning("Modo nativo tools: respuesta sin tool_calls ni contenido")
            except requests.exceptions.Timeout:
                raise OllamaError("Ollama inference timed out.", 504) from None
            except requests.exceptions.ConnectionError:
                raise OllamaError("Ollama is unavailable.", 503) from None
            except requests.exceptions.HTTPError as exc:
                if exc.response is not None and exc.response.status_code == 404:
                    raise OllamaError("The configured chat model is unavailable.", 503) from None
                logger.warning("Native tools failed; trying JSON routing.")
            except Exception:
                logger.warning("Native tools failed; trying JSON routing.")

        # Fallback: usar los mensajes originales (incluyen SYSTEM_ROUTING_PROMPT)
        if routing:
            LocalOllamaClient._mode_used.set("prompt_json")
            payload["format"] = "json"
            logger.info("Modo fallback: prompt JSON (sin tools nativo)")

        try:
            response = requests.post(url, json=payload, timeout=OLLAMA_CHAT_TIMEOUT)
            response.raise_for_status()
            return response.json()["message"]["content"]
        except requests.exceptions.Timeout:
            raise OllamaError("Ollama inference timed out.", 504) from None
        except requests.exceptions.ConnectionError:
            raise OllamaError("Ollama is unavailable.", 503) from None
        except requests.exceptions.HTTPError as exc:
            if exc.response is not None and exc.response.status_code == 404:
                raise OllamaError("The configured chat model is unavailable.", 503) from None
            raise OllamaError("Ollama rejected the inference request.") from None
        except Exception:
            raise OllamaError("Invalid response from Ollama.") from None

    @staticmethod
    def installed_models() -> list[str]:
        """List local models without initiating inference or pulling models."""
        try:
            response = requests.get(
                f"{OLLAMA_BASE_URL}/api/tags", timeout=OLLAMA_DISCOVERY_TIMEOUT
            )
            response.raise_for_status()
            return [item["name"] for item in response.json()["models"]]
        except requests.exceptions.Timeout:
            raise OllamaError("Ollama discovery timed out.", 504) from None
        except requests.exceptions.ConnectionError:
            raise OllamaError("Ollama is unavailable.", 503) from None
        except Exception:
            raise OllamaError("Unable to read installed Ollama models.") from None

    @staticmethod
    def has_model(model: str, installed: list[str]) -> bool:
        def canonical(name: str) -> str:
            return name if ":" in name.rsplit("/", 1)[-1] else f"{name}:latest"
        return canonical(model) in {canonical(name) for name in installed}

    @staticmethod
    def require_model(model: str) -> None:
        if not LocalOllamaClient.has_model(model, LocalOllamaClient.installed_models()):
            raise OllamaError(f"Configured model '{model}' is not installed.", 503)
