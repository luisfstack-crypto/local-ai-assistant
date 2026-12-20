from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Status = Literal["pending", "processing", "completed", "rejected", "manual_review", "failed"]
Priority = Literal["low", "medium", "high"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
ProcedureType = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Notes = Annotated[str, StringConstraints(max_length=4000)]
Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
AutomationFlag = Annotated[int, Field(strict=True, ge=0, le=1)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WorkflowCreate(InputModel):
    applicant_name: Name
    procedure_type: ProcedureType
    curp: Identifier | None = None
    rfc: Identifier | None = None
    nss: Identifier | None = None
    status: Status = "pending"
    priority: Priority = "medium"
    result: Notes | None = None
    remarks: Notes | None = None
    processed_by_automation: AutomationFlag = 0
    error_message: Notes | None = None

    model_config = ConfigDict(json_schema_extra={"examples": [
        {"applicant_name": "Ana García", "procedure_type": "licencia", "priority": "high"}
    ]})


class WorkflowPatch(InputModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"status": "completed", "remarks": "Reviewed"}]})

    applicant_name: Name | None = None
    procedure_type: ProcedureType | None = None
    curp: Identifier | None = None
    rfc: Identifier | None = None
    nss: Identifier | None = None
    status: Status | None = None
    priority: Priority | None = None
    result: Notes | None = None
    remarks: Notes | None = None
    processed_by_automation: AutomationFlag | None = None
    error_message: Notes | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field.")
        for field in ("applicant_name", "procedure_type", "status", "priority", "processed_by_automation"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")
        return self


class Workflow(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "id": 1, "applicant_name": "Ana García", "procedure_type": "licencia",
        "curp": None, "rfc": None, "nss": None, "status": "pending", "priority": "high",
        "result": None, "remarks": None, "processed_by_automation": 0,
        "error_message": None, "created_at": "2026-12-20T22:36:08",
        "updated_at": "2026-12-20T22:36:08",
    }]})

    id: int
    applicant_name: str
    procedure_type: str
    curp: str | None
    rfc: str | None
    nss: str | None
    status: Status
    priority: Priority
    result: str | None
    remarks: str | None
    processed_by_automation: int | None
    error_message: str | None
    created_at: datetime | None
    updated_at: datetime | None


class WorkflowPage(BaseModel):
    items: list[Workflow]
    total: int
    limit: int
    offset: int


class Health(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"status": "ok", "database": "ok"}]})

    status: Literal["ok"]
    database: Literal["ok"]


class ModelList(BaseModel):
    models: list[str]
    chat_model: str
    embedding_model: str
    chat_available: bool
    embedding_available: bool


class SystemStatus(ModelList):
    status: Literal["ok", "degraded"]
    ollama_available: bool
    database: Literal["ok"]
    ollama_error: str | None = None


class ChatRequest(InputModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"message": "Lista los trámites pendientes", "allow_mutations": False}]})

    message: Message
    allow_mutations: bool = Field(default=False, strict=True)


class ChatResponse(BaseModel):
    response: str
    tool: str
    mode: str
    needs_input: bool
    confirmation_required: bool = False
    tool_executed: bool
    synthesis_error: str | None = None
    tool_result: dict | None = None


class SearchRequest(InputModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"query": "¿Cómo funciona la máquina de estados?", "top_k": 2}]})

    query: Message
    top_k: int = Field(default=2, strict=True, ge=1, le=20)


class SearchResponse(BaseModel):
    context_injected: str
    latency_ms: float
    top_k: int
    chunks_found: int
    found: bool


class Statistics(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "total_records": 1, "completed": 1, "pending": 0,
        "failed": 0, "automated_count": 0,
    }]})

    total_records: int
    completed: int
    pending: int
    failed: int
    automated_count: int


class ErrorResponse(BaseModel):
    detail: str
