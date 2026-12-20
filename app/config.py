import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
STORAGE_DIR = BASE_DIR / "storage"
CHROMA_PATH = STORAGE_DIR / "chroma_db"
REPORTS_DIR = STORAGE_DIR / "reports"
LOGS_DIR = BASE_DIR / os.getenv("LOGS_DIR", "logs")

STORAGE_DIR.mkdir(parents=True, exist_ok=True)
CHROMA_PATH.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
DATABASE_PATH = os.getenv("DATABASE_PATH", "storage/app_data.db")
DATABASE_PATH = str(BASE_DIR / DATABASE_PATH) if DATABASE_PATH != ":memory:" else DATABASE_PATH

# Modo de Function Calling: "auto" intenta tools nativo, "prompt" solo JSON por prompt
FC_MODE = os.getenv("FC_MODE", "auto")

# Timeouts in seconds. Ollama discovery stays short so status is responsive.
OLLAMA_DISCOVERY_TIMEOUT = float(os.getenv("OLLAMA_DISCOVERY_TIMEOUT", "3"))
OLLAMA_CHAT_TIMEOUT = float(os.getenv("OLLAMA_CHAT_TIMEOUT", "60"))
OLLAMA_EMBED_TIMEOUT = float(os.getenv("OLLAMA_EMBED_TIMEOUT", "15"))
API_PORT = int(os.getenv("API_PORT", "8000"))
API_CORS_ORIGINS = [
    origin.strip() for origin in os.getenv(
        "API_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",") if origin.strip()
]
