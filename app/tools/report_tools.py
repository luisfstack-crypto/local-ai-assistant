from typing import Dict, Any, Optional
from app.services.tramite_service import TramiteService
from app.services.report_service import ReportService
from app.rag.retriever import VectorRetriever


def obtener_tramites_pendientes(limite: int = 10) -> Dict[str, Any]:
    """Obtiene la cola de trámites pendientes y en revisión manual.

    Args:
        limite: Cantidad máxima de registros a devolver por cada cola (default: 10).

    Returns:
        Diccionario con success (bool), pending_queue (lista) y manual_review_queue (lista).
    """
    limite = int(limite) if limite else 10
    records = TramiteService.fetch_procedures(status="pending", limit=limite)
    reviews = TramiteService.fetch_procedures(status="manual_review", limit=limite)
    return {"success": True, "pending_queue": records, "manual_review_queue": reviews}


def obtener_tramites_fallidos(limite: int = 10) -> Dict[str, Any]:
    """Obtiene la cola de trámites en estado 'failed'.

    Args:
        limite: Cantidad máxima de registros a devolver (default: 10).

    Returns:
        Diccionario con success (bool) y failed_queue (lista de trámites fallidos).
    """
    limite = int(limite) if limite else 10
    records = TramiteService.fetch_procedures(status="failed", limit=limite)
    return {"success": True, "failed_queue": records}


def generar_reporte_cierre(limite: int = 10) -> Dict[str, Any]:
    """Genera un archivo .txt con el reporte de cierre administrativo del día.

    Calcula las métricas actuales y escribe un reporte físico en disco.

    Args:
        limite: Cantidad máxima de registros a considerar (default: 10).

    Returns:
        Diccionario con success (bool), exported_file_path (str) y status (str).
    """
    limite = int(limite) if limite else 10
    saved_path = ReportService.emit_physical_report(limit=limite)
    return {"success": True, "exported_file_path": saved_path, "status": "Archivo .txt creado exitosamente."}


def generar_resumen_del_dia() -> Dict[str, Any]:
    """Calcula y devuelve métricas agregadas del día desde la base de datos.

    Obtiene total de trámites, completados, pendientes, fallidos y automatizados.

    Returns:
        Diccionario con success (bool) y realtime_metrics (dict con las métricas).
    """
    metrics = ReportService.calculate_metrics()
    return {"success": True, "realtime_metrics": metrics}


def buscar_conocimiento_sistema(pregunta: str) -> Dict[str, Any]:
    """Consulta la base de conocimiento RAG en ChromaDB sobre el sistema.

    Útil cuando el usuario pregunta sobre arquitectura, estados, políticas o
    funcionamiento interno del sistema.

    Args:
        pregunta: Texto de la consulta del usuario.

    Returns:
        Diccionario con success (bool), query_executed (str), injected_context (str)
        y telemetry_metrics (dict con latencia, top_k y nodos recuperados).
    """
    retriever = VectorRetriever()
    retrieval_payload = retriever.retrieve_context(pregunta, top_k=2)
    return {
        "success": True,
        "query_executed": pregunta,
        "injected_context": retrieval_payload["context_injected"],
        "telemetry_metrics": {
            "latency_ms": retrieval_payload["latency_ms"],
            "top_k_limit": retrieval_payload["top_k"],
            "retrieved_nodes": retrieval_payload["chunks_found"]
        }
    }
