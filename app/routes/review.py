from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from typing import List
from ..models import ReviewItem, ReviewDecision # Assuming these models are correctly defined
from ..services.storage import job_paths, write_json, read_json, get_all_job_ids
import os
import json # Required for reading json data

router = APIRouter()

# --- Helper function (simulated progress and data fetching) ---
# NOTE: In a full implementation, you would use a dedicated progress store 
# (e.g., Redis, database) and merge data from the initial plan file.
def _get_job_data_and_status(job_id: str) -> dict:
    """Reads review and plan data, calculates mock progress, and merges."""
    p = job_paths(job_id)
    review_data = {"job_id": job_id, "status": "pending", "notes": None, "progress": 0, "filename": f"data_{job_id}.unknown"}
    plan_data = {}
    
    # 1. Load review data (for status, notes, and CRITICAL: result_csv_path)
    try:
        review_data.update(read_json(p["review_json"]))
    except FileNotFoundError:
        # If no review yet, try to get basic data from plan
        pass 

    # 2. Load plan data (for filename, created_at, etc.)
    try:
        # Assuming job_paths() doesn't return 'plan_json', let's fix the KeyError risk:
        # If job_paths() *should* return 'plan_json', ensure it's added in storage.py
        pass # Leaving this out for now since 'plan_json' isn't in your storage.py

    except KeyError:
        # Catch the KeyError if job_paths(job_id) doesn't return 'plan_json' 
        pass

    
    # 3. Simulate progress based on status
    status = review_data.get("status", "pending").lower()
    
    if status == "completed" or status == "approved":
        review_data["progress"] = 100
        # Ensure we don't hit KeyError if p is incomplete due to a storage failure
        try:
            # We don't need 'output_filepath' anymore, the processor saves the final path
            pass 
        except KeyError:
            pass
    elif status == "processing":
        # Mock half-way progress for simplicity
        review_data["progress"] = 50 
    elif status == "failed" or status == "rejected":
        review_data["progress"] = 100
        
    return review_data

# ----------------------------------------------------------------------
# ENDPOINTS
# ----------------------------------------------------------------------

@router.post("/submit", response_model=ReviewItem)
async def submit(job_id: str, notes: str | None = None):
    p = job_paths(job_id)
    # Fetch existing data to preserve details like filename/created_at
    item = _get_job_data_and_status(job_id)
    
    item["job_id"] = job_id
    item["status"] = "pending"
    item["notes"] = notes
    
    write_json(p["review_json"], item)
    return ReviewItem(**item)


@router.get("/jobs", response_model=List[ReviewItem])
async def jobs_status(): # Renamed from 'status' to avoid confusion with internal status variable
    """Returns the status list of all existing jobs."""
    jobs: List[ReviewItem] = []
    
    # 1. Get all recorded job IDs from the storage system
    job_ids = get_all_job_ids() 
    
    # 2. Iterate through each job ID and fetch its details
    for job_id in job_ids:
        try:
            # Use the helper to get the merged data, ensuring it has all ReviewItem fields
            merged_data = _get_job_data_and_status(job_id)
            jobs.append(ReviewItem(**merged_data))
        except Exception as e:
            # This logic should be updated based on what exceptions you actually get
            if "'plan_json'" in str(e):
                print(f"Warning: Skipping job ID {job_id} due to potential missing data structure.")
            else:
                print(f"Error processing review for job ID {job_id}: {e}")
            continue

    return jobs


@router.post("/decide", response_model=ReviewItem)
async def decide(decision: ReviewDecision):
    p = job_paths(decision.job_id)
    
    # Fetch existing data to update it
    rec = _get_job_data_and_status(decision.job_id)

    if rec.get("status") is None:
        raise HTTPException(404, "No job record found to review.")
        
    if decision.decision not in ("approve","reject"):
        raise HTTPException(400, "decision must be approve|reject")
        
    rec["status"] = "approved" if decision.decision == "approve" else "rejected"
    rec["notes"] = decision.notes
    
    # Recalculate progress and output path based on new status
    if rec["status"] == "approved":
        rec["progress"] = 100
        # NOTE: When approved, we don't automatically have the final CSV.
        # The frontend calls /ingest/execute, which runs the processor.
        # For simplicity, we just update status here and wait for execution.
        
    write_json(p["review_json"], rec)
    return ReviewItem(**rec)


@router.get("/jobs/download/{job_id}")
async def download_processed_data(job_id: str):
    """Allows downloading of the final processed CSV file for a completed job."""
    
    # 1. Fetch job data (which includes the result_csv_path saved by the processor)
    try:
        review_data = _get_job_data_and_status(job_id)
        
        # 🌟 CRITICAL CHANGE: Use the result_csv_path saved by the processor
        file_path = review_data.get("result_csv_path") 
        
        if not file_path:
             raise HTTPException(
                 status_code=404, 
                 detail=f"Result CSV path not recorded for job ID {job_id}. Has the plan been executed?"
             )
        
        # Get filename for download
        original_filename = review_data.get("filename", f"data_{job_id}")
        base, _ = os.path.splitext(original_filename)
        
        # 🌟 Set the correct download filename
        download_filename = f"{base}_processed.csv" 
    
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Job record not found for ID {job_id}. Error: {e}")
    
    # 2. Check if the file exists on disk
    if not os.path.exists(file_path):
        # If file is missing, check status to provide a meaningful error
        status = review_data.get("status", "unknown").lower()
        
        if status != "completed" and status != "approved":
            # Job isn't finished yet
            raise HTTPException(
                status_code=400, 
                detail=f"Job status is '{status}'. Only completed jobs can be downloaded."
            )
        else:
            # Status is completed but file is gone
            raise HTTPException(
                status_code=500, 
                detail=f"Processed CSV file is missing from storage for ID {job_id} (Status: {status})."
            )
            
    # 3. Return the file
    return FileResponse(
        path=file_path,
        media_type='text/csv', # 🌟 Set the correct MIME type for CSV
        filename=download_filename,
    )