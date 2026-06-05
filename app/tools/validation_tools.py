from typing import Dict, Any
from app.services.tramite_service import TramiteService

def validar_datos_tramite(tramite_id: int) -> Dict[str, Any]:
    """Valida que un trámite tenga los datos obligatorios (CURP, RFC, NSS).

    Busca el trámite por ID y verifica si tiene CURP, RFC y NSS completos.

    Args:
        tramite_id: ID numérico del trámite a validar.

    Returns:
        Diccionario con procedure_id (int), is_valid (bool),
        missing_attributes (lista de campos faltantes) y message (str).
    """
    record = TramiteService.fetch_by_id(tramite_id)
    if not record:
        return {"success": False, "error": f"Trámite ID {tramite_id} no existe."}

    missing_fields = []
    if not record.get("curp"):
        missing_fields.append("curp")
    if not record.get("rfc"):
        missing_fields.append("rfc")
    if not record.get("nss"):
        missing_fields.append("nss")

    is_valid = len(missing_fields) == 0
    return {
        "procedure_id": tramite_id,
        "is_valid": is_valid,
        "missing_attributes": missing_fields,
        "message": "Trámite válido y completo." if is_valid else f"Faltan parámetros: {missing_fields}"
    }


def procesar_tramite_simulado(tramite_id: int) -> Dict[str, Any]:
    """Ejecuta el pipeline de procesamiento automático de un trámite.

    Primero valida los datos del trámite. Si falta CURP, RFC o NSS, lo desvía
    a revisión manual. Si está completo, lo marca como completed.

    Args:
        tramite_id: ID numérico del trámite a procesar.

    Returns:
        Diccionario con success (bool), assigned_route (str) y mensaje descriptivo.
    """
    validation_res = validar_datos_tramite(tramite_id)
    if "error" in validation_res:
        return {"success": False, "error": validation_res["error"]}

    if not validation_res["is_valid"]:
        TramiteService.update_procedure_status(
            tramite_id, status="manual_review",
            remarks="Revisión automática detectó ausencia de datos obligatorios.",
            error_msg="Ausencia de identificadores.", auto=1
        )
        return {"success": True, "assigned_route": "manual_review", "reason": "La ausencia de CURP, RFC o NSS desvió el trámite a revisión manual."}

    TramiteService.update_procedure_status(
        tramite_id, status="completed",
        remarks="Procesamiento exitoso y liberado de forma automática.",
        auto=1
    )
    return {"success": True, "assigned_route": "completed", "message": "Procesamiento automático completado de manera exitosa."}
