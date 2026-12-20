from unittest.mock import Mock

import pytest
import requests
from fastapi.testclient import TestClient

from app.api import app
from app import config
from app.llm import ollama_client
from app.rag import ingest, retriever


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(ingest, "CHROMA_PATH", tmp_path / "chroma")
    monkeypatch.setattr(retriever, "CHROMA_PATH", tmp_path / "chroma")
    from app.services import report_service
    monkeypatch.setattr(report_service, "REPORTS_DIR", tmp_path)
    # Every test defaults to offline, never a real model request.
    monkeypatch.setattr(ollama_client.requests, "get", Mock(side_effect=requests.ConnectionError))
    monkeypatch.setattr(ollama_client.requests, "post", Mock(side_effect=requests.ConnectionError))
    with TestClient(app, base_url="http://localhost") as test_client:
        yield test_client


def endpoint(path):
    return "/api/v1" + path


def create(client, **fields):
    return client.post(endpoint("/workflows"), json={
        "applicant_name": "Ana García", "procedure_type": "licencia", **fields
    })


def online(monkeypatch):
    response = Mock()
    response.json.return_value = {"models": [
        {"name": config.OLLAMA_MODEL}, {"name": config.EMBEDDING_MODEL}
    ]}
    monkeypatch.setattr(ollama_client.requests, "get", Mock(return_value=response))


def test_health_and_offline_status(client):
    assert client.get(endpoint("/health")).json() == {"status": "ok", "database": "ok"}
    status = client.get(endpoint("/status")).json()
    assert status["status"] == "degraded"
    assert status["ollama_available"] is False
    assert client.get(endpoint("/models")).status_code == 503
    assert client.post(endpoint("/chat"), json={"message": "Hola"}).status_code == 503
    assert client.post(endpoint("/search"), json={"query": "estados"}).status_code == 503


def test_workflow_crud(client):
    response = create(client, curp="FAKE", priority="high")
    assert response.status_code == 201
    record = response.json()
    url = endpoint(f"/workflows/{record['id']}")
    assert response.headers["Location"] == url
    assert client.get(url).json() == record
    updated = client.patch(url, json={"status": "completed", "curp": None, "result": "ok"})
    assert updated.status_code == 200
    assert updated.json()["curp"] is None
    assert updated.json()["status"] == "completed"
    assert updated.json()["applicant_name"] == record["applicant_name"]
    assert client.delete(url).status_code == 403
    assert client.delete(url, headers={"X-Confirm-Delete": "true"}).status_code == 204
    assert client.get(url).status_code == 404


def test_filters_pagination_statistics(client):
    create(client, priority="high", status="completed", processed_by_automation=1)
    create(client, priority="high", status="pending")
    create(client, procedure_type="otro", status="failed")
    page = client.get(endpoint("/workflows"), params={"priority": "high", "limit": 1, "offset": 1}).json()
    assert page["total"] == 2 and len(page["items"]) == 1
    assert page["items"][0]["status"] == "completed"
    assert client.get(endpoint("/workflows"), params={"status": "pending", "procedure_type": "licencia"}).json()["total"] == 1
    assert client.get(endpoint("/statistics")).json() == {
        "total_records": 3, "completed": 1, "pending": 1, "failed": 1, "automated_count": 1
    }
    assert client.get(endpoint("/statistics?limit=1")).json()["failed"] == 1


@pytest.mark.parametrize("fields", [
    {"applicant_name": " "}, {"status": "invalid"}, {"priority": "urgent"},
    {"procedure_type": ""}, {"processed_by_automation": 2}, {"unknown": "sensitive"},
])
def test_create_validation(client, fields):
    response = create(client, **fields)
    assert response.status_code == 422
    assert "sensitive" not in response.text
    assert client.get(endpoint("/statistics")).json()["total_records"] == 0


@pytest.mark.parametrize("patch", [{}, {"status": None}, {"applicant_name": ""}, {"id": 2}])
def test_patch_validation(client, patch):
    path = endpoint(f"/workflows/{create(client).json()['id']}")
    assert client.patch(path, json=patch).status_code == 422


def test_missing_and_invalid_resources(client):
    path = endpoint("/workflows/999")
    assert client.get(path).status_code == 404
    assert client.patch(path, json={"status": "pending"}).status_code == 404
    assert client.delete(path, headers={"X-Confirm-Delete": "true"}).status_code == 404
    assert client.get(endpoint("/workflows/0")).status_code == 422
    assert client.get(endpoint("/workflows?limit=101")).status_code == 422
    assert client.post(endpoint("/search"), json={"query": "x", "top_k": 0}).status_code == 422


def test_models_and_missing_model(client, monkeypatch):
    online(monkeypatch)
    assert client.get(endpoint("/models")).json()["chat_available"]
    assert client.get(endpoint("/status")).json()["status"] == "ok"
    ollama_client.requests.get.return_value.json.return_value = {"models": []}
    assert client.post(endpoint("/chat"), json={"message": "Hola"}).status_code == 503
    assert client.get(endpoint("/status")).json()["status"] == "degraded"


def mock_chat(monkeypatch, tool, arguments, synthesis="Trámite listo."):
    online(monkeypatch)
    route = Mock()
    route.json.return_value = {"message": {"tool_calls": [
        {"function": {"name": tool, "arguments": arguments}}
    ]}}
    answer = Mock()
    answer.json.return_value = {"message": {"content": synthesis}}
    monkeypatch.setattr(ollama_client, "FC_MODE", "auto")
    monkeypatch.setattr(ollama_client.requests, "post", Mock(side_effect=[route, answer]))


def test_chat_native_mutation_confirmation(client, monkeypatch):
    args = {"nombre": "Ana", "tipo_tramite": "licencia"}
    mock_chat(monkeypatch, "crear_tramite", args)
    result = client.post(endpoint("/chat"), json={"message": "Crear expediente"}).json()
    assert result["confirmation_required"] and not result["tool_executed"]
    assert client.get(endpoint("/statistics")).json()["total_records"] == 0
    mock_chat(monkeypatch, "crear_tramite", args)
    result = client.post(endpoint("/chat"), json={"message": "Crear expediente", "allow_mutations": True}).json()
    assert result["tool_executed"] and result["response"] == "Trámite listo."
    assert client.get(endpoint("/statistics")).json()["total_records"] == 1


def test_chat_model_cannot_execute_arbitrary_tool(client, monkeypatch):
    mock_chat(monkeypatch, "delete_procedure", {"tramite_id": 1})
    assert client.post(endpoint("/chat"), json={"message": "Delete", "allow_mutations": True}).status_code == 502


def test_chat_invalid_tool_arguments(client, monkeypatch):
    mock_chat(monkeypatch, "listar_tramites", {"limite": -1})
    assert client.post(endpoint("/chat"), json={"message": "Listar"}).status_code == 502


def test_timeout_and_upstream_error(client, monkeypatch):
    online(monkeypatch)
    monkeypatch.setattr(ollama_client.requests, "post", Mock(side_effect=requests.Timeout))
    assert client.post(endpoint("/chat"), json={"message": "Hola"}).status_code == 504
    monkeypatch.setattr(ollama_client.requests, "get", Mock(side_effect=requests.Timeout))
    assert client.get(endpoint("/models")).status_code == 504


def test_actual_rag_with_mock_embeddings(client, monkeypatch):
    online(monkeypatch)
    monkeypatch.setattr(ingest.OllamaEmbeddingBridge, "__call__", lambda self, input: [[1.0, 0.5] for _ in input])
    ingest.ingest_static_knowledge()
    result = client.post(endpoint("/search"), json={"query": "estados", "top_k": 3})
    assert result.status_code == 200
    assert result.json()["chunks_found"] == 3
    assert result.json()["context_injected"]


def test_cors_and_openapi(client):
    response = client.options(endpoint("/workflows/1"), headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "DELETE",
        "Access-Control-Request-Headers": "X-Confirm-Delete",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert client.post(endpoint("/workflows"), json={"applicant_name": "Ana", "procedure_type": "x"},
                       headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    assert len(client.get("/openapi.json").json()["paths"]) == 8


def test_synthesis_failure_preserves_committed_operation(client, monkeypatch):
    mock_chat(monkeypatch, "crear_tramite", {"nombre": "Ana", "tipo_tramite": "licencia"})
    routing_response = next(ollama_client.requests.post.side_effect)
    ollama_client.requests.post.side_effect = [routing_response, requests.Timeout()]
    result = client.post(endpoint("/chat"), json={"message": "Crear", "allow_mutations": True})
    assert result.status_code == 200
    assert result.json()["tool_executed"]
    assert result.json()["synthesis_error"]
    assert result.json()["tool_result"]["procedure_id"]
    assert client.get(endpoint("/statistics")).json()["total_records"] == 1


def test_missing_knowledge_index(client, monkeypatch):
    online(monkeypatch)
    result = client.post(endpoint("/search"), json={"query": "estados"})
    assert result.status_code == 503
    assert "index" in result.json()["detail"]


def test_chat_asks_for_missing_input(client, monkeypatch):
    mock_chat(monkeypatch, "crear_tramite", {})
    result = client.post(endpoint("/chat"), json={"message": "Crear", "allow_mutations": True})
    assert result.status_code == 200
    assert result.json()["needs_input"]
    assert not result.json()["tool_executed"]
