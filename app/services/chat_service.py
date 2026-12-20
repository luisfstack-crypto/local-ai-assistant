from app.llm.ollama_client import LocalOllamaClient
from app.llm.prompts import SYSTEM_ROUTING_PROMPT, SYNTHESIS_SYSTEM_PROMPT, SYNTHESIS_USER_TEMPLATE


def route_message(message: str) -> str:
    return LocalOllamaClient.prompt_inference(
        [
            {"role": "system", "content": SYSTEM_ROUTING_PROMPT},
            {"role": "user", "content": message},
        ],
        options={"temperature": 0.0},
    )


def synthesize_message(message: str, tool_name: str, payload: dict) -> str:
    return LocalOllamaClient.prompt_inference(
        [
            {"role": "system", "content": SYNTHESIS_SYSTEM_PROMPT},
            {"role": "user", "content": SYNTHESIS_USER_TEMPLATE.format(
                user_input=message, tool_name=tool_name, tool_result=str(payload)
            )},
        ],
        routing=False,
    )
