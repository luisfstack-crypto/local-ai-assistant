#!/bin/bash

# --- CREACIÓN DE DIRECTORIOS ---
echo "Creando estructura de directorios..."
mkdir -p app/llm app/rag app/tools app/services docs tests storage/chroma_db storage/reports

# Crear archivos __init__.py para que Python reconozca los módulos
touch app/__init__.py
touch app/llm/__init__.py
touch app/rag/__init__.py
touch app/tools/__init__.py
touch app/services/__init__.py
touch tests/__init__.py

# --- ARCHIVOS DE CONFIGURACIÓN Y BASE DE DATOS ---

cat << 'EOF' > app/config.py
import os
from pathlib import Path

# Directorio raíz del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
CHROMA_PATH = STORAGE_DIR / "chroma_db"
REPORTS_DIR = STORAGE_DIR / "reports"

# Garantizar que existan las carpetas físicas de almacenamiento
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
CHROMA_PATH.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Configuraciones para la IA y Base de Datos local
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
DATABASE_PATH = os.getenv("DATABASE_PATH", str(STORAGE_DIR / "app_data.db"))
EOF

cat << 'EOF' > app/database.py
import sqlite3
from app.config import DATABASE_PATH

def get_db_connection() -> sqlite3.Connection:
    """Establece una conexión activa a SQLite."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def initialize_database() -> None:
    """Inicializa el esquema relacional de la base de datos."""
    with get_db_connection() as conn:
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
EOF

cat << 'EOF' > app/models.py
from pydantic import BaseModel, Field
from typing import Optional, List

class ProcedureSchema(BaseModel):
    id: Optional[int] = None
    applicant_name: str = Field(..., min_length=2)
    curp: Optional[str] = None
    rfc: Optional[str] = None
    nss: Optional[str] = None
    procedure_type: str
    status: str = "pending"
    priority: str = "medium"
    result: Optional[str] = None
    remarks: Optional[str] = None
    processed_by_automation: int = 0
    error_message: Optional[str] = None
EOF

# --- CAPA DE SERVICIOS (LÓGICA DE NEGOCIO EN SQLITE) ---

cat << 'EOF' > app/services/tramite_service.py
from typing import List, Dict, Any, Optional
from app.database import get_db_connection

class TramiteService:
    @staticmethod
    def insert_procedure(data: Dict[str, Any]) -> int:
        """Guarda un nuevo trámite en SQLite."""
        with get_db_connection() as conn:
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
        with get_db_connection() as conn:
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
        with get_db_connection() as conn:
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
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM procedures WHERE id = ?", (procedure_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    @staticmethod
    def log_action(action: str, agent: str, details: str) -> None:
        """Registra una acción interna de auditoría."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO activity_logs (action_performed, executed_by, details) VALUES (?, ?, ?)", (action, agent, details))
            conn.commit()
EOF

cat << 'EOF' > app/services/report_service.py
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
EOF

# --- CAPA DE CONOCIMIENTO (RAG EN CHROMADB) ---

cat << 'EOF' > app/rag/knowledge_base.txt
=== SYSTEM CORE ARCHITECTURE AND PURPOSE ===
El Gestor Inteligente de Trámites Locales es una plataforma diseñada para despachos legales y de administración pública. Permite organizar solicitudes, validar datos, disminuir el trabajo manual, detectar errores de forma temprana y automatizar flujos administrativos de cierre. Opera offline para asegurar la privacidad total de los datos ciudadanos y eliminar los costos por tokens consumidos de servicios cloud externos.

=== STATE MACHINE CONSTRAINTS ===
Cada trámite registrado en la base de datos transita de forma controlada por los siguientes estados:
- pending: Fase inicial del trámite. Aún no ha sido validado estructuralmente.
- processing: Ciclo simulado donde el sistema ejecuta el pipeline de procesamiento automático.
- completed: El trámite cumple con todas las reglas y datos mandatorios (CURP, RFC y NSS).
- rejected: El trámite no cumple con el formato o viola reglas de validación estructurales.
- manual_review: Estado asignado de forma automática cuando hacen falta datos esenciales pero se requiere auditoría humana.
- failed: Ocurrió una excepción del sistema durante el procesamiento o una falla de lógica inesperada.

=== ARCHITECTURAL ROLE DIVISION ===
- Procesamiento en Backend (Python): Gestiona de forma determinista la lógica de negocio, las transacciones a SQLite, la creación de archivos físicos y las validaciones de datos tradicionales.
- LLM Local (Ollama): Actúa como un ruteador semántico interpretando la intención del usuario para traducirla a un formato estructurado JSON. Sintetiza explicaciones y respuestas conversacionales en base a la información determinista inyectada por el backend.

=== RAG VS FUNCTION CALLING GUIDELINES ===
- RAG (Generación Aumentada por Recuperación): Se ejecuta de manera EXCLUSIVA cuando el operador pregunta sobre arquitectura, justificación del uso de IA local, flujos técnicos de estados de trámites, o políticas de operación internas descritas en la documentación estática.
- Function Calling (Llamadas a Funciones): Se invoca de manera EXCLUSIVA cuando el operador solicita realizar una acción de negocio o consultar datos dinámicos en base de datos (crear registros, validar un trámite existente, listar pendientes, emitir un cierre administrativo real, o calcular métricas del día).
EOF

cat << 'EOF' > app/rag/ingest.py
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))

import requests
import chromadb
from app.config import CHROMA_PATH, OLLAMA_BASE_URL, EMBEDDING_MODEL

class OllamaEmbeddingBridge:
    def __call__(self, input: list) -> list:
        embeddings = []
        for text in input:
            res = requests.post(
                f"{OLLAMA_BASE_URL}/api/embeddings",
                json={"model": EMBEDDING_MODEL, "prompt": text}
            )
            embeddings.append(res.json()["embedding"])
        return embeddings

def ingest_static_knowledge() -> None:
    kb_path = Path(__file__).resolve().parent / "knowledge_base.txt"
    if not kb_path.exists():
        print(f"[Error] No se encontró el archivo: {kb_path}")
        return

    print(f"Leyendo documentación de: {kb_path}")
    with open(kb_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Fragmentación básica por párrafos
    paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
    chunks = []
    
    for i, para in enumerate(paragraphs):
        chunk_text = para
        if i > 0:
            overlap_prefix = "[Vínculo de Contexto] " + paragraphs[i-1][-150:] + "\n"
            chunk_text = overlap_prefix + chunk_text
        chunks.append(chunk_text)

    chroma_client = chromadb.PersistentClient(path=str(CHROMA_PATH))
    embedding_fn = OllamaEmbeddingBridge()
    
    collection = chroma_client.get_or_create_collection(
        name="system_knowledge",
        embedding_function=embedding_fn,
        metadata={"hnsw:space": "cosine"}
    )

    existing = collection.get()
    if existing and existing["ids"]:
        collection.delete(ids=existing["ids"])

    ids = [f"chunk_id_{idx}" for idx in range(len(chunks))]
    metadatas = [{"source": "knowledge_base.txt", "index": idx} for idx in range(len(chunks))]

    collection.add(documents=chunks, ids=ids, metadatas=metadatas)
    print(f"Éxito: {len(chunks)} fragmentos indexados en ChromaDB.")

if __name__ == "__main__":
    ingest_static_knowledge()
EOF

cat << 'EOF' > app/rag/retriever.py
import time
from typing import Dict, Any
import chromadb
from app.config import CHROMA_PATH
from app.rag.ingest import OllamaEmbeddingBridge

class VectorRetriever:
    def __init__(self):
        self.chroma_client = chromadb.PersistentClient(path=str(CHROMA_PATH))
        self.embedding_fn = OllamaEmbeddingBridge()
        self.collection = self.chroma_client.get_collection(
            name="system_knowledge", 
            embedding_function=self.embedding_fn
        )

    def retrieve_context(self, query: str, top_k: int = 2) -> Dict[str, Any]:
        start_time = time.perf_counter()
        results = self.collection.query(query_texts=[query], n_results=top_k)
        latency = (time.perf_counter() - start_time) * 1000
        documents = results.get("documents", [[]])[0]
        
        return {
            "context_injected": "\n\n".join(documents) if documents else "",
            "latency_ms": round(latency, 2),
            "top_k": top_k,
            "chunks_found": len(documents),
            "found": len(documents) > 0
        }
EOF

# --- CAPA DE HERRAMIENTAS (TOOLS DISPONIBLES EN LLM) ---

cat << 'EOF' > app/tools/tramite_tools.py
from typing import Dict, Any, Optional
from app.services.tramite_service import TramiteService

def crear_tramite(nombre: str, tipo_tramite: str, curp: Optional[str] = None, rfc: Optional[str] = None, nss: Optional[str] = None) -> Dict[str, Any]:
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
    records = TramiteService.fetch_procedures(status=estado, limit=limite)
    return {"success": True, "count": len(records), "data": records}

def cambiar_estado_tramite(tramite_id: int, estado: str, observaciones: Optional[str] = None) -> Dict[str, Any]:
    valid_states = ['pending', 'processing', 'completed', 'rejected', 'manual_review', 'failed']
    if estado not in valid_states:
        return {"success": False, "error": f"Estado destino inválido: {estado}"}
        
    updated = TramiteService.update_procedure_status(tramite_id, status=estado, remarks=observaciones)
    if updated:
        TramiteService.log_action("STATE_MUTATION", "LLM_Agent", f"Trámite {tramite_id} cambiado a {estado}")
        return {"success": True, "procedure_id": tramite_id, "new_status": estado}
    return {"success": False, "error": "No se encontró el trámite indicado."}
EOF

cat << 'EOF' > app/tools/validation_tools.py
from typing import Dict, Any
from app.services.tramite_service import TramiteService

def validar_datos_tramite(tramite_id: int) -> Dict[str, Any]:
    record = TramiteService.fetch_by_id(tramite_id)
    if not record:
        return {"success": False, "error": f"Trámite ID {tramite_id} no existe."}
        
    missing_fields = []
    if not record.get("curp"): missing_fields.append("curp")
    if not record.get("rfc"): missing_fields.append("rfc")
    if not record.get("nss"): missing_fields.append("nss")
    
    is_valid = len(missing_fields) == 0
    return {
        "procedure_id": tramite_id,
        "is_valid": is_valid,
        "missing_attributes": missing_fields,
        "message": "Trámite válido y completo." if is_valid else f"Faltan parámetros: {missing_fields}"
    }

def procesar_tramite_simulado(tramite_id: int) -> Dict[str, Any]:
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
EOF

cat << 'EOF' > app/tools/report_tools.py
from typing import Dict, Any, Optional
from app.services.tramite_service import TramiteService
from app.services.report_service import ReportService
from app.rag.retriever import VectorRetriever

def obtener_tramites_pendientes(limite: int = 10) -> Dict[str, Any]:
    records = TramiteService.fetch_procedures(status="pending", limit=limite)
    reviews = TramiteService.fetch_procedures(status="manual_review", limit=limite)
    return {"success": True, "pending_queue": records, "manual_review_queue": reviews}

def obtener_tramites_fallidos(limite: int = 10) -> Dict[str, Any]:
    records = TramiteService.fetch_procedures(status="failed", limit=limite)
    return {"success": True, "failed_queue": records}

def generar_reporte_cierre(limite: int = 10) -> Dict[str, Any]:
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
EOF

# --- CAPA DE INFERENCIA DE IA (OLLAMA CLIENT & ROUTER) ---

cat << 'EOF' > app/llm/ollama_client.py
import requests
from typing import Dict, Any, List, Optional
from app.config import OLLAMA_BASE_URL, OLLAMA_MODEL

class LocalOllamaClient:
    @staticmethod
    def prompt_inference(messages: List[Dict[str, str]], options: Optional[Dict[str, Any]] = None) -> str:
        url = f"{OLLAMA_BASE_URL}/api/chat"
        payload = {
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": False
        }
        if options:
            payload["options"] = options
            
        try:
            response = requests.post(url, json=payload, timeout=45)
            response.raise_for_status()
            return response.json()["message"]["content"]
        except Exception as e:
            return f'{{"tool_name": "error", "arguments": {{"message": "Error de inferencia de red: {str(e)}"}} }}'
EOF

cat << 'EOF' > app/llm/prompts.py
SYSTEM_ROUTING_PROMPT = """You are the intent parsing router for an offline procedural manager.
Your sole job is to read user intents and translate them into a single structured JSON block matching available local function contracts.

CRITICAL INSTRUCTIONS:
1. Always respond with a valid raw JSON object. Never add conversational prefixes, markdown code blocks, or explanations outside the JSON block.
2. If the parameters supplied by the operator are insufficient to fulfill the requested tool signature, DO NOT hallucinate values. Instead, you MUST route to 'ask_user'.

### AVAILABLE LOCAL FUNCTION TOOL SCHEMAS ###

1. crear_tramite
   Arguments: {"nombre": str, "tipo_tramite": str, "curp": str|null, "rfc": str|null, "nss": str|null}
2. validar_datos_tramite
   Arguments: {"tramite_id": int}
3. listar_tramites
   Arguments: {"estado": str|null, "limite": int}
4. procesar_tramite_simulado
   Arguments: {"tramite_id": int}
5. cambiar_estado_tramite
   Arguments: {"tramite_id": int, "estado": str, "observaciones": str|null}
6. obtener_tramites_pendientes
   Arguments: {"limite": int}
7. obtener_tramites_fallidos
   Arguments: {"limite": int}
8. generar_reporte_cierre
   Arguments: {"limite": int}
9. generar_resumen_del_dia
   Arguments: {}
10. buscar_conocimiento_sistema
    Arguments: {"pregunta": str}
    *Use this tool ONLY if the user asks about system architecture, how the app functions, why local AI is used, or data states.

### EXPECTED OUTPUT FORMATS ###

Standard Tool Target:
{
  "tool_name": "crear_tramite",
  "arguments": {
    "nombre": "Juan Pérez",
    "tipo_tramite": "acta_nacimiento",
    "curp": "XYZ"
  }
}

Incomplete Parameters Route (ask_user fallback):
{
  "tool_name": "ask_user",
  "arguments": {
    "missing": ["tipo_tramite"],
    "message": "Por favor, especifica qué tipo de trámite deseas crear para Juan Pérez."
  }
}
"""

SYNTHESIS_PROMPT_TEMPLATE = """You are the communication layer of the administrative platform.
The backend has securely intercepted your tool decision and executed the local Python function.
Review the user query and the accurate output returned from the database infrastructure below.
Write a clear, professional, concise summary response to the user in Spanish. Do not invent details.

User Input: {user_input}
Tool Selected: {tool_name}
Backend Functional Execution Outcome: {tool_result}

Provide your conversational response in Spanish below:
"""
EOF

cat << 'EOF' > app/llm/tool_router.py
import json
import re
import time
from typing import Dict, Any, Tuple

from app.tools.tramite_tools import crear_tramite, listar_tramites, cambiar_estado_tramite
from app.tools.validation_tools import validar_datos_tramite, procesar_tramite_simulado
from app.tools.report_tools import obtener_tramites_pendientes, obtener_tramites_fallidos, generar_reporte_cierre, generar_resumen_del_dia, buscar_conocimiento_sistema

class FunctionalToolRouter:
    def __init__(self):
        self.tool_registry = {
            "crear_tramite": crear_tramite,
            "listar_tramites": listar_tramites,
            "cambiar_estado_tramite": cambiar_estado_tramite,
            "validar_datos_tramite": validar_datos_tramite,
            "procesar_tramite_simulado": procesar_tramite_simulado,
            "obtener_tramites_pendientes": obtener_tramites_pendientes,
            "obtener_tramites_fallidos": obtener_tramites_fallidos,
            "generar_reporte_cierre": generar_reporte_cierre,
            "generar_resumen_del_dia": generar_resumen_del_dia,
            "buscar_conocimiento_sistema": buscar_conocimiento_sistema
        }

    def clean_and_parse_json(self, raw_text: str) -> Dict[str, Any]:
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^
EOF
