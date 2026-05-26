from pydantic import BaseModel, Field
from typing import Optional, List

class ProcedureSchema(BaseModel):
    id: Optional[int] = None
    applicant_name: str = Field(..., min_length=2)
    curp: Optional[str] = None
    rfc: Optional[str] = None
    nss: Optional[str] = None
    procedure_type: str
    status: str = "pending"
    priority: str = "medium"
    result: Optional[str] = None
    remarks: Optional[str] = None
    processed_by_automation: int = 0
    error_message: Optional[str] = None
