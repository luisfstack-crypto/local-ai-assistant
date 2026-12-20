import sqlite3
from contextlib import closing
from pathlib import Path
from app.config import DATABASE_PATH

def get_db_connection() -> sqlite3.Connection:
    """Establece una conexión activa a SQLite."""
    if DATABASE_PATH != ":memory:":
        Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def initialize_database() -> None:
    """Inicializa el esquema relacional de la base de datos."""
    with closing(get_db_connection()) as conn, conn:
        cursor = conn.cursor()
        
        # Tabla transaccional para los trámites
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS procedures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                applicant_name TEXT NOT NULL,
                curp TEXT,
                rfc TEXT,
                nss TEXT,
                procedure_type TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('pending', 'processing', 'completed', 'rejected', 'manual_review', 'failed')),
                priority TEXT NOT NULL CHECK (priority IN ('low', 'medium', 'high')),
                result TEXT,
                remarks TEXT,
                processed_by_automation INTEGER DEFAULT 0,
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Tabla de logs para auditoría de acciones
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action_performed TEXT NOT NULL,
                executed_by TEXT NOT NULL,
                details TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Índices de optimización de velocidad de lectura
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_procedures_status ON procedures(status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_procedures_curp ON procedures(curp)")
        
        conn.commit()
