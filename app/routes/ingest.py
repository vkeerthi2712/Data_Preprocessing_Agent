import uuid
import json 
from fastapi import APIRouter, UploadFile, File, HTTPException
from typing import Dict, Any, List # Import List for the new execution model
from pydantic import BaseModel, Field # Import BaseModel and Field for the new execution model

# Import the necessary services and models
from ..services import storage as storage_svc
from ..services import processor as processor_svc
from ..models import UploadResponse, PlanResponse, ExecuteResponse # Assuming these are defined in models.py
# Assuming a PlanStep model exists in models.py (or we define a local one for execution)
# To avoid introducing new files, I'll define the required execution model here, 
# assuming PlanStep is either available or defined similarly.
# NOTE: If you have a separate models.py, move these into it.

# Assuming the structure of a PlanStep from the frontend/agent
class PlanStep(BaseModel):
    name: str = Field(..., description="The internal name of the transformation step.")
    description: str = Field(..., description="User-friendly description of the step.")
    params: Dict[str, Any] = Field(..., description="Parameters required for the step function.")
    reason: str = Field("User selected.", description="Reason for including the step.")
    status: str = Field("accepted", description="Status after user acceptance.")

class PlanExecutionRequest(BaseModel):
    # This matches the payload the frontend sends
    steps: List[PlanStep] = Field(..., description="List of accepted steps for execution.")

router = APIRouter()

# ----------------------------------------------------------------------
# Helper to create a new job entry for the review system
# ----------------------------------------------------------------------
def create_new_job(job_id: str, file_details: UploadFile) -> Dict[str, Any]:
    """Creates a new job ID and an initial review JSON record."""
    p = storage_svc.job_paths(job_id)

    initial_job_data = {
        "job_id": job_id,
        "filename": file_details.filename,
        "content_type": file_details.content_type,
        "status": "uploaded",
        "notes": "File uploaded and waiting for conversion.",
        "upload_path": "", # This will be updated later
    }
    
    # Write the initial job status to the review directory
    storage_svc.write_json(p["review_json"], initial_job_data)

    return initial_job_data

# ----------------------------------------------------------------------
# The Upload Endpoint (Responsible for job creation and starting process)
# ----------------------------------------------------------------------
@router.post("/upload", response_model=UploadResponse)
async def upload(file: UploadFile = File(...)):
    """Handles file upload, saves the file, initializes a new job, and starts processing."""
    
    print(f"ROUTE: Received upload for file: {file.filename} (Type: {file.content_type})")
    
    job_id = str(uuid.uuid4())
    
    try:
        # 1. Create a new job record immediately
        job_state = create_new_job(job_id, file)
        
        # 2. Save the uploaded file content to disk
        upload_path = await storage_svc.save_upload(job_id, file)

        # 3. Update the job record with the final upload path
        job_state["upload_path"] = upload_path
        
        # Reload job paths to ensure we get the correct review_json path
        p = storage_svc.job_paths(job_id) 
        
        # Update the review JSON on disk with the final path
        storage_svc.write_json(p["review_json"], job_state)

        # 4. CRITICAL FIX: Start the background processing job
        processor_svc.run_preprocessing_job(job_id, file.filename)

        # 5. Return the response model
        return UploadResponse(
            job_id=job_id,
            filename=file.filename,
            stored_path=upload_path
        )

    except Exception as e:
        print(f"ERROR: Failed to process upload: {e}")
        # Return a 500 error to the client
        raise HTTPException(
            status_code=500, 
            detail=f"An internal server error occurred during file upload: {e}"
        )

# ----------------------------------------------------------------------
# The GET Plan Endpoint (Fetches the generated plan)
# ----------------------------------------------------------------------
@router.get("/plan/{job_id}", response_model=PlanResponse)
def get_plan(job_id: str):
    """Fetches the generated action plan and schema summary for review."""
    
    paths = storage_svc.job_paths(job_id)
    review_path = paths["review_json"]
    
    try:
        # Check if the review file exists and load its content
        with open(review_path, 'r') as f:
            review_data = json.load(f)
            
    except FileNotFoundError:
        # If the file is not found, the job ID is invalid or the job hasn't started/failed.
        raise HTTPException(
            status_code=404,
            detail=f"Job ID '{job_id}' not found or processing has not started."
        )
    except Exception as e:
        # Handle other file reading errors
        raise HTTPException(
            status_code=500,
            detail=f"Error reading review data for job {job_id}: {str(e)}"
        )
        
    # Check if the plan data is actually in the review file
    if review_data.get("status") != "pending_review":
        
        # A more robust check:
        if not review_data.get("schema") or not review_data.get("suggested_steps"):
            raise HTTPException(
                status_code=404,
                detail=f"Action plan not yet ready for job {job_id}. Current status: {review_data.get('status', 'Unknown')}"
            )

    # Assuming PlanResponse is structured to receive the contents of the review_data
    return review_data


# ----------------------------------------------------------------------
# CRITICAL FIX: The POST Execute Endpoint (Runs the *selected* plan)
# ----------------------------------------------------------------------
@router.post("/execute/{job_id}", response_model=ExecuteResponse)
async def execute_plan(job_id: str, req: PlanExecutionRequest):
    """
    Triggers the execution of the user-selected plan steps against the staged data.
    """
    print(f"ROUTE: Received execute request for job: {job_id}")

    if not req.steps:
         raise HTTPException(
            status_code=400,
            detail="Cannot execute an empty plan. No steps were accepted by the client."
        )

    # 1. Check current status to ensure it's runnable
    paths = storage_svc.job_paths(job_id)
    try:
        review_data = storage_svc.read_json(paths["review_json"])
    except FileNotFoundError:
        raise HTTPException(404, detail=f"Job {job_id} not found.")

    current_status = review_data.get("status")

    if current_status not in ["pending_review", "approved", "rejected", "failed"]:
        raise HTTPException(
            status_code=400,
            detail=f"Job {job_id} is currently in status '{current_status}' and cannot be executed."
        )
    
    # 2. Save the final *accepted* plan to the job metadata.
    # The processor will use this saved list of steps.
    accepted_steps_data = [step.dict(exclude_unset=True) for step in req.steps]
    
    # Store the accepted steps in the review file (or a dedicated plan file)
    review_data["accepted_steps"] = accepted_steps_data
    
    # 3. Update status to processing
    review_data["status"] = "processing"
    review_data["notes"] = f"Plan execution started with {len(accepted_steps_data)} selected steps."
    storage_svc.write_json(paths["review_json"], review_data)

    # 4. Start the execution in the background, passing the explicit steps
    # NOTE: The processor must be updated to use the explicit steps passed here, 
    # OR read them from the review file key "accepted_steps". We rely on the latter.
    processor_svc.run_plan_execution(job_id)

    # 5. Return an immediate status update
    return ExecuteResponse(
        job_id=job_id,
        status="processing",
        message="Plan execution has been initiated successfully with selected steps."
    )