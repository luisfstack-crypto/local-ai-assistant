from contextlib import closing
from typing import List, Dict, Any, Optional
from app.database import get_db_connection

class TramiteService:
    @staticmethod
    def insert_procedure(data: Dict[str, Any], *, return_record: bool = False) -> int | dict:
        """Guarda un nuevo trámite en SQLite."""
        with closing(get_db_connection()) as conn, conn:
            cursor = conn.cursor()
            query = """
                INSERT INTO procedures (applicant_name, curp, rfc, nss, procedure_type, status, priority, remarks, result, processed_by_automation, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            cursor.execute(query, (
                data["applicant_name"], data.get("curp"), data.get("rfc"),
                data.get("nss"), data["procedure_type"], data.get("status", "pending"),
                data.get("priority", "medium"), data.get("remarks"), data.get("result"),
                data.get("processed_by_automation", 0), data.get("error_message")
            ))
            new_id = cursor.lastrowid
            if return_record:
                cursor.execute(
                    "INSERT INTO activity_logs (action_performed, executed_by, details) VALUES (?, ?, ?)",
                    ("CREATE_PROCEDURE", "API", f"Procedure ID {new_id}"),
                )
                return dict(conn.execute("SELECT * FROM procedures WHERE id = ?", (new_id,)).fetchone())
            return new_id

    @staticmethod
    def fetch_procedures(status: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        records, _ = TramiteService.list_procedures(status=status, limit=limit)
        return records

    @staticmethod
    def list_procedures(status=None, priority=None, procedure_type=None, limit=10, offset=0):
        filters = {
            "status": status, "priority": priority, "procedure_type": procedure_type
        }
        clauses = [f"{column} = ?" for column, value in filters.items() if value is not None]
        values = [value for value in filters.values() if value is not None]
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with closing(get_db_connection()) as conn, conn:
            conn.execute("BEGIN")
            total = conn.execute("SELECT COUNT(*) FROM procedures" + where, values).fetchone()[0]
            rows = conn.execute(
                "SELECT * FROM procedures" + where + " ORDER BY id DESC LIMIT ? OFFSET ?",
                [*values, limit, offset],
            ).fetchall()
            return [dict(row) for row in rows], total

    @staticmethod
    def patch_procedure(procedure_id: int, changes: dict) -> Optional[dict]:
        allowed = {
            "applicant_name", "curp", "rfc", "nss", "procedure_type", "status",
            "priority", "result", "remarks", "processed_by_automation", "error_message",
        }
        if not changes or not changes.keys() <= allowed:
            raise ValueError("Invalid update fields.")
        assignments = ", ".join(f"{column} = ?" for column in changes)
        with closing(get_db_connection()) as conn, conn:
            row = conn.execute(
                f"UPDATE procedures SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE id = ? RETURNING *",
                [*changes.values(), procedure_id],
            ).fetchone()
            if row:
                conn.execute(
                    "INSERT INTO activity_logs (action_performed, executed_by, details) VALUES (?, ?, ?)",
                    ("UPDATE_PROCEDURE", "API", f"Procedure ID {procedure_id}"),
                )
            return dict(row) if row else None

    @staticmethod
    def delete_procedure(procedure_id: int) -> bool:
        with closing(get_db_connection()) as conn, conn:
            deleted = conn.execute("DELETE FROM procedures WHERE id = ?", (procedure_id,)).rowcount
            if deleted:
                conn.execute(
                    "INSERT INTO activity_logs (action_performed, executed_by, details) VALUES (?, ?, ?)",
                    ("DELETE_PROCEDURE", "API", f"Procedure ID {procedure_id}"),
                )
            return bool(deleted)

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
