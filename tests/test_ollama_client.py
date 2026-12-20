from unittest.mock import Mock

from app.llm import ollama_client
from app.llm.prompts import SYNTHESIS_SYSTEM_PROMPT, SYSTEM_ROUTING_PROMPT


def test_synthesis_preserves_prompt_and_omits_tools(monkeypatch):
    monkeypatch.setattr(ollama_client, "FC_MODE", "auto")
    response = Mock()
    response.json.return_value = {"message": {"content": "Trámite creado."}}
    post = Mock(return_value=response)
    monkeypatch.setattr(ollama_client.requests, "post", post)
    messages = [{"role": "system", "content": SYNTHESIS_SYSTEM_PROMPT}]
    result = ollama_client.LocalOllamaClient.prompt_inference(messages, routing=False)
    assert result == "Trámite creado."
    payload = post.call_args.kwargs["json"]
    assert payload["messages"] == messages
    assert "tools" not in payload
    assert "format" not in payload


def test_native_text_falls_back_to_json_routing(monkeypatch):
    monkeypatch.setattr(ollama_client, "FC_MODE", "auto")
    native = Mock()
    native.json.return_value = {"message": {"content": "¿Cuál es el nombre?"}}
    fallback = Mock()
    expected = '{"tool_name": "ask_user", "arguments": {"message": "Falta nombre"}}'
    fallback.json.return_value = {"message": {"content": expected}}
    post = Mock(side_effect=[native, fallback])
    monkeypatch.setattr(ollama_client.requests, "post", post)
    messages = [{"role": "system", "content": SYSTEM_ROUTING_PROMPT}]
    assert ollama_client.LocalOllamaClient.prompt_inference(messages) == expected
    assert "tools" in post.call_args_list[0].kwargs["json"]
    assert post.call_args_list[1].kwargs["json"]["format"] == "json"


def test_native_tool_call_is_normalized(monkeypatch):
    import json

    monkeypatch.setattr(ollama_client, "FC_MODE", "auto")
    response = Mock()
    response.json.return_value = {
        "message": {"tool_calls": [{"function": {
            "name": "listar_tramites", "arguments": {"limite": 2},
        }}]},
    }
    monkeypatch.setattr(ollama_client.requests, "post", Mock(return_value=response))
    messages = [{"role": "system", "content": SYSTEM_ROUTING_PROMPT}]
    result = ollama_client.LocalOllamaClient.prompt_inference(messages)
    assert json.loads(result) == {
        "tool_name": "listar_tramites", "arguments": {"limite": 2},
    }
    assert ollama_client.LocalOllamaClient.get_mode() == "nativo_tools"
