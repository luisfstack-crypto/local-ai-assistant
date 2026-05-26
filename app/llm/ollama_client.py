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
