from contextlib import closing
from typing import List, Dict, Any, Optional
from app.database import get_db_connection

class TramiteService:
    @staticmethod
    def insert_procedure(data: Dict[str, Any]) -> int:
        """Guarda un nuevo trámite en SQLite."""
        with closing(get_db_connection()) as conn, conn:
            cursor = conn.cursor()
            query = """
                INSERT INTO procedures (applicant_name, curp, rfc, nss, procedure_type, status, priority, remarks)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """
            cursor.execute(query, (
                data["applicant_name"], data.get("curp"), data.get("rfc"),
                data.get("nss"), data["procedure_type"], data.get("status", "pending"),
                data.get("priority", "medium"), data.get("remarks")
            ))
            conn.commit()
            return cursor.lastrowid

    @staticmethod
    def fetch_procedures(status: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        """Busca registros de trámites en base de datos."""
        with closing(get_db_connection()) as conn, conn:
            cursor = conn.cursor()
            if status:
                query = "SELECT * FROM procedures WHERE status = ? ORDER BY id DESC LIMIT ?"
                cursor.execute(query, (status, limit))
            else:
                query = "SELECT * FROM procedures ORDER BY id DESC LIMIT ?"
                cursor.execute(query, (limit,))
            return [dict(row) for row in cursor.fetchall()]

    @staticmethod
    def update_procedure_status(procedure_id: int, status: str, remarks: Optional[str] = None, error_msg: Optional[str] = None, auto: int = 0) -> bool:
        """Modifica el estado de un trámite."""
        with closing(get_db_connection()) as conn, conn:
            cursor = conn.cursor()
            query = """
                UPDATE procedures 
                SET status = ?, remarks = COALESCE(?, remarks), error_message = ?, processed_by_automation = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """
            cursor.execute(query, (status, remarks, error_msg, auto, procedure_id))
            conn.commit()
            return cursor.rowcount > 0

    @staticmethod
    def fetch_by_id(procedure_id: int) -> Optional[Dict[str, Any]]:
        """Encuentra un trámite por su ID de forma unívoca."""
        with closing(get_db_connection()) as conn, conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM procedures WHERE id = ?", (procedure_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    @staticmethod
    def log_action(action: str, agent: str, details: str) -> None:
        """Registra una acción interna de auditoría."""
        with closing(get_db_connection()) as conn, conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO activity_logs (action_performed, executed_by, details) VALUES (?, ?, ?)", (action, agent, details))
            conn.commit()
