from contextlib import closing
import datetime
from typing import Optional
from typing import Dict, Any
from app.database import get_db_connection
from app.config import REPORTS_DIR


class ReportService:
    @staticmethod
    def calculate_metrics(limit: Optional[int] = None) -> Dict[str, Any]:
        """Calcula métricas agregadas de negocio en tiempo real."""
        with closing(get_db_connection()) as conn, conn:
            cursor = conn.cursor()
            query = """
                SELECT
                    COUNT(*),
                    SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END),
                    SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END),
                    SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END),
                    SUM(processed_by_automation)
                FROM (SELECT * FROM procedures ORDER BY id DESC LIMIT ?)
            """
            cursor.execute(query, (-1 if limit is None else limit,))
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
        """Genera un archivo .txt de cierre administrativo en español.

        Args:
            limit: Cantidad máxima de registros a considerar (default: 10).

        Returns:
            Ruta del archivo de reporte generado.
        """
        metrics = ReportService.calculate_metrics(limit=limit)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        report_filename = REPORTS_DIR / f"cierre_administrativo_{timestamp}.txt"

        with open(report_filename, "w", encoding="utf-8") as file:
            file.write("=" * 50 + "\n")
            file.write("   REPORTE DE CIERRE ADMINISTRATIVO\n")
            file.write("=" * 50 + "\n")
            file.write(f"Fecha de generación: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n")
            file.write(f"Límite de registros: {limit}\n")
            file.write("-" * 50 + "\n")
            file.write(f"Total de trámites registrados: {metrics['total_records']}\n")
            file.write(f"Completados exitosamente: {metrics['completed']}\n")
            file.write(f"Pendientes por procesar: {metrics['pending']}\n")
            file.write(f"Fallos en ejecución: {metrics['failed']}\n")
            file.write(f"Procesados por automatización: {metrics['automated_count']}\n")
            file.write("-" * 50 + "\n")
            file.write("Observaciones:\n")
            file.write(f"  - Trámites completados: {metrics['completed']}\n")
            file.write(f"  - Trámites en cola: {metrics['pending']}\n")
            file.write(f"  - Tasa de automatización: {((metrics['automated_count'] / max(metrics['total_records'], 1)) * 100):.1f}%\n")
            file.write("=" * 50 + "\n")
            file.write("   CIERRE ADMINISTRATIVO GENERADO AUTOMÁTICAMENTE\n")
            file.write("=" * 50 + "\n")

        return str(report_filename)
