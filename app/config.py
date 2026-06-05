import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
CHROMA_PATH = STORAGE_DIR / "chroma_db"
REPORTS_DIR = STORAGE_DIR / "reports"
LOGS_DIR = BASE_DIR / "logs"

STORAGE_DIR.mkdir(parents=True, exist_ok=True)
CHROMA_PATH.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
DATABASE_PATH = os.getenv("DATABASE_PATH", str(STORAGE_DIR / "app_data.db"))

# Modo de Function Calling: "auto" intenta tools nativo, "prompt" solo JSON por prompt
FC_MODE = os.getenv("FC_MODE", "auto")

# Modelos recomendados para mejor rendimiento (configura con OLLAMA_MODEL):
# - llama3.2:3b  (balance velocidad/calidad)
# - mistral:7b   (bueno para tareas estructuradas)
# - qwen2.5:7b   (excelente para tool calling)
# - llama3.2:1b  (fallback mínimo, puede fallar en JSON complejo)
"""
RECOMENDACIÓN: Para Function Calling confiable, usa un modelo de al menos 3B parámetros.
Ejemplo:
  export OLLAMA_MODEL=llama3.2:3b
  ollama pull llama3.2:3b
"""
