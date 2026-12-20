"""Versioned local HTTP interface for the existing assistant."""
from contextlib import asynccontextmanager, closing
import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, FastAPI, Header, HTTPException, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import config
from app.api_models import (
    ChatRequest, ChatResponse, ErrorResponse, Health, ModelList, Priority,
    SearchRequest, SearchResponse, Statistics, Status, SystemStatus,
    Workflow, WorkflowCreate, WorkflowPage, WorkflowPatch,
)
from app.database import get_db_connection, initialize_database
from app.llm.errors import OllamaError
from app.llm.ollama_client import LocalOllamaClient
from app.llm.tool_router import FunctionalToolRouter
from app.rag.retriever import VectorRetriever
from app.services.chat_service import route_message, synthesize_message
from app.services.report_service import ReportService
from app.services.tramite_service import TramiteService


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="Local AI Assistant", version="1.0.0",
    description="Local workflow management, Ollama Function Calling and knowledge search. "
                "Administrative endpoints work independently of Ollama.",
    lifespan=lifespan,
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.add_middleware(
    CORSMiddleware, allow_origins=config.API_CORS_ORIGINS,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-Confirm-Delete"],
)


@app.middleware("http")
async def reject_untrusted_mutations(request: Request, call_next):
    origin = request.headers.get("origin")
    local_origins = {
        f"http://localhost:{config.API_PORT}", f"http://127.0.0.1:{config.API_PORT}",
        f"http://{request.headers.get('host')}",
    }
    if request.method in {"POST", "PATCH", "DELETE"} and origin and origin not in (
        set(config.API_CORS_ORIGINS) | local_origins
    ):
        return JSONResponse(status_code=403, content={"detail": "Origin is not allowed."})
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Never echo submitted values, which may include personal identifiers.
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]})


@app.exception_handler(OllamaError)
async def ollama_error(request: Request, exc: OllamaError):
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.exception_handler(sqlite3.Error)
async def database_error(request: Request, exc: sqlite3.Error):
    return JSONResponse(status_code=503, content={"detail": "SQLite operation failed."})


router = APIRouter(prefix="/api/v1")
WorkflowId = Annotated[int, Path(ge=1, le=2**63 - 1)]
UPSTREAM_ERRORS = {
    503: {"model": ErrorResponse, "description": "Ollama, a required model or local data is unavailable."},
    504: {"model": ErrorResponse, "description": "Ollama timed out."},
    502: {"model": ErrorResponse, "description": "Invalid upstream response or tool execution failure."},
}
NOT_FOUND = {404: {"model": ErrorResponse, "description": "Workflow does not exist."}}


def check_database():
    with closing(get_db_connection()) as conn:
        conn.execute("SELECT id FROM procedures LIMIT 1").fetchone()


def model_info(installed: list[str]) -> dict:
    return {
        "models": installed,
        "chat_model": config.OLLAMA_MODEL,
        "embedding_model": config.EMBEDDING_MODEL,
        "chat_available": LocalOllamaClient.has_model(config.OLLAMA_MODEL, installed),
        "embedding_available": LocalOllamaClient.has_model(config.EMBEDDING_MODEL, installed),
    }


@router.get("/health", tags=["System"], response_model=Health)
def health():
    """Check the API and SQLite without contacting Ollama."""
    check_database()
    return {"status": "ok", "database": "ok"}


@router.get("/status", tags=["System"], response_model=SystemStatus)
def system_status():
    """Report database and Ollama readiness, including missing configured models."""
    check_database()
    try:
        info = model_info(LocalOllamaClient.installed_models())
        ready = info["chat_available"] and info["embedding_available"]
        return {**info, "status": "ok" if ready else "degraded",
                "ollama_available": True, "database": "ok"}
    except OllamaError as exc:
        return {**model_info([]), "status": "degraded", "ollama_available": False,
                "database": "ok", "ollama_error": str(exc)}


@router.get("/models", tags=["System"], response_model=ModelList, responses=UPSTREAM_ERRORS)
def models():
    """Discover installed Ollama models and configured model availability."""
    return model_info(LocalOllamaClient.installed_models())


@router.post("/chat", tags=["AI"], response_model=ChatResponse, responses=UPSTREAM_ERRORS)
def chat(body: ChatRequest):
    """Select and execute one registered tool, then synthesize a local response."""
    LocalOllamaClient.require_model(config.OLLAMA_MODEL)
    raw = route_message(body.message)
    execution, metrics = FunctionalToolRouter().route_and_execute(
        raw, allow_mutations=body.allow_mutations
    )
    needs_input = bool(metrics["missing_parameters_flag"] or metrics["missing_required_args"])
    confirmation = metrics.get("confirmation_required", False)
    result = {
        "tool": metrics["tool_selected"], "mode": metrics["mode_used"],
        "needs_input": needs_input, "confirmation_required": confirmation,
        "tool_executed": metrics["execution_success"] and not needs_input,
        "tool_result": execution["payload"] if metrics["execution_success"] and not needs_input else None,
    }
    if needs_input:
        return {**result, "response": str(execution["payload"].get("message", "More input is required."))}
    if not metrics["execution_success"]:
        raise HTTPException(
            metrics.get("upstream_status", 502),
            metrics["error_captured"] if "upstream_status" in metrics else "The selected tool could not be executed.",
        )
    try:
        answer = synthesize_message(body.message, metrics["tool_selected"], execution["payload"])
    except OllamaError as exc:
        # The tool may already have committed a mutation. Preserve that outcome
        # so clients do not retry a completed action after a synthesis failure.
        return {**result, "response": "The tool completed, but the model could not summarize the result.",
                "synthesis_error": str(exc)}
    return {**result, "response": answer}


@router.get("/workflows", tags=["Workflows"], response_model=WorkflowPage)
def list_workflows(
    status: Status | None = None, priority: Priority | None = None,
    procedure_type: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
):
    """List procedures, newest first, with exact-match filters and offset pagination."""
    items, total = TramiteService.list_procedures(status, priority, procedure_type, limit, offset)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("/workflows", tags=["Workflows"], response_model=Workflow, status_code=201)
def create_workflow(body: WorkflowCreate, response: Response):
    """Create a workflow in SQLite."""
    record = TramiteService.insert_procedure(body.model_dump(), return_record=True)
    response.headers["Location"] = f"/api/v1/workflows/{record['id']}"
    return record


@router.get("/workflows/{workflow_id}", tags=["Workflows"], response_model=Workflow, responses=NOT_FOUND)
def get_workflow(workflow_id: WorkflowId):
    """Read a workflow by its numeric ID."""
    record = TramiteService.fetch_by_id(workflow_id)
    if record is None:
        raise HTTPException(404, "Workflow not found.")
    return record


@router.patch("/workflows/{workflow_id}", tags=["Workflows"], response_model=Workflow, responses=NOT_FOUND)
def patch_workflow(workflow_id: WorkflowId, body: WorkflowPatch):
    """Update only the fields supplied. Explicit null clears nullable fields."""
    record = TramiteService.patch_procedure(workflow_id, body.model_dump(exclude_unset=True))
    if record is None:
        raise HTTPException(404, "Workflow not found.")
    return record


@router.delete("/workflows/{workflow_id}", tags=["Workflows"], status_code=204,
               responses={**NOT_FOUND, 403: {"model": ErrorResponse, "description": "Confirmation required."}})
def delete_workflow(
    workflow_id: WorkflowId,
    x_confirm_delete: Annotated[Literal["true"] | None, Header()] = None,
):
    """Permanently delete one record. Send X-Confirm-Delete: true to confirm."""
    if x_confirm_delete != "true":
        raise HTTPException(403, "Send X-Confirm-Delete: true to confirm deletion.")
    if not TramiteService.delete_procedure(workflow_id):
        raise HTTPException(404, "Workflow not found.")
    return Response(status_code=204)


@router.post("/search", tags=["Knowledge"], response_model=SearchResponse, responses=UPSTREAM_ERRORS)
def search(body: SearchRequest):
    """Search the local knowledge collection using the configured embedding model."""
    LocalOllamaClient.require_model(config.EMBEDDING_MODEL)
    try:
        return VectorRetriever().retrieve_context(body.query, top_k=body.top_k)
    except OllamaError:
        raise
    except Exception:
        raise HTTPException(503, "Local knowledge index is unavailable.") from None


@router.get("/statistics", tags=["Statistics"], response_model=Statistics)
def statistics(limit: Annotated[int | None, Query(ge=1, le=10000)] = None):
    """Aggregate all stored records, or the latest limit records."""
    return ReportService.calculate_metrics(limit)


app.include_router(router)
