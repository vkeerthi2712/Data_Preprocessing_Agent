from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

class UploadResponse(BaseModel):
    job_id: str
    filename: str
    stored_path: str

class PlanRequest(BaseModel):
    job_id: str

class PlanStep(BaseModel):
    name: str
    description: str
    params: Dict[str, Any] = {}

class PlanResponse(BaseModel):
    job_id: str
    suggested_steps: List[PlanStep]
    schema: Dict[str, Any]

class TransformRequest(BaseModel):
    job_id: str
    accepted_steps: List[str] = Field(default_factory=list)
    params: Dict[str, Dict[str, Any]] = Field(default_factory=dict)

class PreviewResponse(BaseModel):
    job_id: str
    head: List[Dict[str, Any]]
    schema: Dict[str, Any]
    summary: Dict[str, Any]

class ReviewItem(BaseModel):
    job_id: str
    status: str  # pending, approved, rejected
    notes: Optional[str] = None

class ReviewDecision(BaseModel):
    job_id: str
    decision: str  # approve/reject
    notes: Optional[str] = None

# --- NEW MODEL ADDED TO SUPPORT execute_plan ENDPOINT ---
class ExecuteResponse(BaseModel):
    job_id: str
    status: str
    message: str
