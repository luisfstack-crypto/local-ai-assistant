import time
from typing import Dict, Any
import chromadb
from chromadb.config import Settings
from app.config import CHROMA_PATH
from app.llm.errors import OllamaError
from app.rag.ingest import OllamaEmbeddingBridge

class VectorRetriever:
    def __init__(self):
        self.chroma_client = chromadb.PersistentClient(
            path=str(CHROMA_PATH), settings=Settings(anonymized_telemetry=False)
        )
        self.embedding_fn = OllamaEmbeddingBridge()
        try:
            self.collection = self.chroma_client.get_collection(
                name="system_knowledge", embedding_function=self.embedding_fn
            )
        except ValueError:
            raise OllamaError("Knowledge index is unavailable. Run python -m app.rag.ingest.", 503) from None

    def retrieve_context(self, query: str, top_k: int = 2) -> Dict[str, Any]:
        start_time = time.perf_counter()
        count = self.collection.count()
        try:
            results = self.collection.query(query_texts=[query], n_results=min(top_k, count)) if count else {}
        except OllamaError:
            raise
        except Exception:
            raise OllamaError("Knowledge retrieval failed. Check the embedding model and index.") from None
        latency = (time.perf_counter() - start_time) * 1000
        documents = results.get("documents", [[]])[0]
        
        return {
            "context_injected": "\n\n".join(documents) if documents else "",
            "latency_ms": round(latency, 2),
            "top_k": top_k,
            "chunks_found": len(documents),
            "found": len(documents) > 0
        }
