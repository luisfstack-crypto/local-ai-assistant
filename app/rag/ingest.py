import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))

import requests
import chromadb
from chromadb.config import Settings
from app.config import CHROMA_PATH, OLLAMA_BASE_URL, EMBEDDING_MODEL, OLLAMA_EMBED_TIMEOUT
from app.llm.errors import OllamaError

class OllamaEmbeddingBridge:
    """
    Implementa la interfaz de embeddings para ChromaDB de forma adaptativa.
    Soporta tanto el endpoint moderno (/api/embed) como el clásico (/api/embeddings).
    """
    def __init__(self):
        # Bandera técnica para rastrear si debemos usar la API moderna o clásica
        self.use_legacy_api = False

    def __call__(self, input: list) -> list:
        embeddings = []
        for text in input:
            success = False
            
            # 1. Intentar con el endpoint moderno (/api/embed) si no se ha detectado legacy previamente
            if not self.use_legacy_api:
                try:
                    res = requests.post(
                        f"{OLLAMA_BASE_URL}/api/embed",
                        json={"model": EMBEDDING_MODEL, "input": text},
                        timeout=OLLAMA_EMBED_TIMEOUT
                    )
                    
                    if res.status_code == 200:
                        response_data = res.json()
                        if "embeddings" in response_data and response_data["embeddings"]:
                            embeddings.append(response_data["embeddings"][0])
                            success = True
                    elif res.status_code == 404:
                        # Si devuelve 404, marcamos el sistema para usar la API clásica
                        self.use_legacy_api = True
                    else:
                        res.raise_for_status()
                except requests.exceptions.Timeout:
                    raise OllamaError("Ollama embedding request timed out.", 504) from None
                except requests.exceptions.ConnectionError:
                    raise OllamaError("Ollama is unavailable.", 503) from None
                except Exception:
                    # Ante cualquier fallo inesperado, intentamos usar el fallback clásico
                    self.use_legacy_api = True

            # 2. Fallback adaptativo: Intentar con el endpoint clásico (/api/embeddings)
            if not success and self.use_legacy_api:
                try:
                    res = requests.post(
                        f"{OLLAMA_BASE_URL}/api/embeddings",
                        json={"model": EMBEDDING_MODEL, "prompt": text},
                        timeout=OLLAMA_EMBED_TIMEOUT
                    )
                    
                    # Manejo explícito de error de modelo faltante en Ollama
                    if res.status_code == 404 or res.status_code == 400:
                        response_data = res.json() if res.content else {}
                        error_msg = response_data.get("error", "")
                        if "not found" in error_msg.lower() or "nomic-embed-text" in error_msg.lower():
                            raise OllamaError(
                                f"El modelo de embeddings '{EMBEDDING_MODEL}' no está instalado en tu Ollama. "
                                f"El modelo debe instalarse antes de utilizar RAG.", 503
                            )
                    
                    res.raise_for_status()
                    response_data = res.json()
                    
                    if "embedding" in response_data:
                        embeddings.append(response_data["embedding"])
                        success = True
                    else:
                        raise KeyError(
                            f"La respuesta clásica de Ollama no contiene la clave 'embedding': {response_data}"
                        )
                except requests.exceptions.Timeout:
                    raise OllamaError("Ollama embedding request timed out.", 504) from None
                except requests.exceptions.ConnectionError:
                    raise OllamaError("Ollama is unavailable.", 503) from None
                except requests.exceptions.HTTPError as http_err:
                    raise OllamaError("Ollama rejected the embedding request.") from None
            
            # Si ambos flujos fallan, lanzamos una excepción descriptiva
            if not success:
                raise RuntimeError(
                    f"No se pudo generar el vector de características. Asegúrate de tener activo Ollama y "
                    f"de haber descargado el modelo ejecutando: 'ollama pull {EMBEDDING_MODEL}'"
                )
                
        return embeddings

def ingest_static_knowledge() -> None:
    """Lee el documento de conocimiento base, realiza el chunking con overlap e indexa en ChromaDB."""
    kb_path = Path(__file__).resolve().parent / "knowledge_base.txt"
    if not kb_path.exists():
        print(f"[Error] El archivo de conocimiento no existe en la ruta: {kb_path}")
        return

    print(f"Leyendo documentación de: {kb_path}")
    with open(kb_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Fragmentación básica por párrafos con solapamiento
    paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
    chunks = []
    
    for i, para in enumerate(paragraphs):
        chunk_text = para
        if i > 0:
            overlap_prefix = "[Vínculo de Contexto] " + paragraphs[i-1][-150:] + "\n"
            chunk_text = overlap_prefix + chunk_text
        chunks.append(chunk_text)

    chroma_client = chromadb.PersistentClient(
        path=str(CHROMA_PATH), settings=Settings(anonymized_telemetry=False)
    )
    embedding_fn = OllamaEmbeddingBridge()
    
    collection = chroma_client.get_or_create_collection(
        name="system_knowledge",
        embedding_function=embedding_fn,
        metadata={"hnsw:space": "cosine"}
    )

    existing_ids = set(collection.get(include=[])["ids"])

    ids = [f"chunk_id_{idx}" for idx in range(len(chunks))]
    metadatas = [{"source": "knowledge_base.txt", "index": idx} for idx in range(len(chunks))]

    if not chunks:
        raise ValueError("La base de conocimiento está vacía.")
    # Generar los embeddings antes de actualizar el índice existente.
    embeddings = embedding_fn(chunks)
    collection.upsert(documents=chunks, ids=ids, metadatas=metadatas, embeddings=embeddings)
    stale_ids = existing_ids.difference(ids)
    if stale_ids:
        collection.delete(ids=list(stale_ids))
    print(f"Éxito: {len(chunks)} fragmentos indexados en ChromaDB.")

if __name__ == "__main__":
    ingest_static_knowledge()

