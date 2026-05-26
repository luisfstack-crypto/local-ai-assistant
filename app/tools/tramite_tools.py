from typing import Dict, Any, Optional
from app.services.tramite_service import TramiteService

def crear_tramite(nombre: str, tipo_tramite: str, curp: Optional[str] = None, rfc: Optional[str] = None, nss: Optional[str] = None) -> Dict[str, Any]:
    # Coerción de tipos para manejo de nulos
    nombre = str(nombre) if nombre else "Desconocido"
    tipo_tramite = str(tipo_tramite) if tipo_tramite else "general"
    curp = str(curp) if curp else None
    rfc = str(rfc) if rfc else None
    nss = str(nss) if nss else None
    
    payload = {
        "applicant_name": nombre,
        "procedure_type": tipo_tramite,
        "curp": curp,
        "rfc": rfc,
        "nss": nss,
        "status": "pending",
        "priority": "medium",
        "remarks": "Creado por la interfaz de inteligencia artificial local."
    }
    new_id = TramiteService.insert_procedure(payload)
    TramiteService.log_action("CREATE_PROCEDURE", "LLM_Agent", f"Tramite ID {new_id} creado.")
    return {"success": True, "procedure_id": new_id, "message": "Trámite insertado en base de datos."}

def listar_tramites(estado: Optional[str] = None, limite: int = 10) -> Dict[str, Any]:
    estado = str(estado) if estado else None
    limite = int(limite) if limite else 10
    records = TramiteService.fetch_procedures(status=estado, limit=limite)
    return {"success": True, "count": len(records), "data": records}

def cambiar_estado_tramite(tramite_id: int, estado: str, observaciones: Optional[str] = None) -> Dict[str, Any]:
    valid_states = ['pending', 'processing', 'completed', 'rejected', 'manual_review', 'failed']
    estado = str(estado).lower() if estado else ''
    observaciones = str(observaciones) if observaciones else None
    try:
        tramite_id = int(tramite_id)
    except (ValueError, TypeError):
        return {"success": False, "error": "ID de trámite inválido."}
        
    if estado not in valid_states:
        return {"success": False, "error": f"Estado destino inválido: {estado}"}
        
    updated = TramiteService.update_procedure_status(tramite_id, status=estado, remarks=observaciones)
    if updated:
        TramiteService.log_action("STATE_MUTATION", "LLM_Agent", f"Trámite {tramite_id} cambiado a {estado}")
        return {"success": True, "procedure_id": tramite_id, "new_status": estado}
    return {"success": False, "error": "No se encontró el trámite indicado."}
