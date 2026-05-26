import datetime
from typing import Dict, Any
from app.database import get_db_connection
from app.config import REPORTS_DIR

class ReportService:
    @staticmethod
    def calculate_metrics() -> Dict[str, Any]:
        """Calcula métricas agregadas de negocio en tiempo real."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 
                    COUNT(*), 
                    SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END), 
                    SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END), 
                    SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END), 
                    SUM(processed_by_automation) 
                FROM procedures
            """)
            row = cursor.fetchone()
            return {
                "total_records": row[0] or 0,
                "completed": row[1] or 0,
                "pending": row[2] or 0,
                "failed": row[3] or 0,
                "automated_count": row[4] or 0
            }

    @staticmethod
    def emit_physical_report(limit: int = 10) -> str:
        """Escribe y guarda un reporte físico (.txt) en disco."""
        metrics = ReportService.calculate_metrics()
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = REPORTS_DIR / f"administrative_closure_{timestamp}.txt"
        
        with open(report_filename, "w", encoding="utf-8") as file:
            file.write("=== ADMINISTRATIVE CLOSURE REPORT ===\n")
            file.write(f"Generated At: {datetime.datetime.now().isoformat()}\n")
            file.write("------------------------------------\n")
            file.write(f"Total Cached Procedures: {metrics['total_records']}\n")
            file.write(f"Completed Cycles: {metrics['completed']}\n")
            file.write(f"Pending Backlog: {metrics['pending']}\n")
            file.write(f"Execution Failures: {metrics['failed']}\n")
            file.write(f"Autonomous Pipeline Executions: {metrics['automated_count']}\n")
            file.write("====================================\n")
            
        return str(report_filename)
