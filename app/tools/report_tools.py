from typing import Dict, Any, Optional
from app.services.tramite_service import TramiteService
from app.services.report_service import ReportService
from app.rag.retriever import VectorRetriever

def obtener_tramites_pendientes(limite: int = 10) -> Dict[str, Any]:
    limite = int(limite) if limite else 10
    records = TramiteService.fetch_procedures(status="pending", limit=limite)
    reviews = TramiteService.fetch_procedures(status="manual_review", limit=limite)
    return {"success": True, "pending_queue": records, "manual_review_queue": reviews}

def obtener_tramites_fallidos(limite: int = 10) -> Dict[str, Any]:
    limite = int(limite) if limite else 10
    records = TramiteService.fetch_procedures(status="failed", limit=limite)
    return {"success": True, "failed_queue": records}

def generar_reporte_cierre(limite: int = 10) -> Dict[str, Any]:
    limite = int(limite) if limite else 10
    saved_path = ReportService.emit_physical_report(limit=limite)
    return {"success": True, "exported_file_path": saved_path, "status": "Archivo .txt creado exitosamente."}

def generar_resumen_del_dia() -> Dict[str, Any]:
    metrics = ReportService.calculate_metrics()
    return {"success": True, "realtime_metrics": metrics}

def buscar_conocimiento_sistema(pregunta: str) -> Dict[str, Any]:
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
