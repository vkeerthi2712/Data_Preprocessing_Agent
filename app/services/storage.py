import os
import json
from typing import Dict, Any, List
# Import necessary for FastAPI file handling
from fastapi import UploadFile

# Define the base directory for storage relative to the project root
# NOTE: Using a relative path 'storage' will create the directory in the project root.
BASE_DIR = os.path.join(os.getcwd(), 'storage')

# Define paths for the specific sub-directories
UPLOADS_DIR = os.path.join(BASE_DIR, 'uploads') # For raw uploaded files
REVIEWS_DIR = os.path.join(BASE_DIR, 'reviews') # For review status JSON files
STAGING_DIR = os.path.join(BASE_DIR, 'staging') # For preprocessed Parquet files
# 🌟 NEW: Define path for the final processed data (CSV/other results)
RESULTS_DIR = os.path.join(BASE_DIR, 'results') # For final output files

def init_storage():
    """
    Initializes the necessary storage directories on application startup.
    This resolves the AttributeError during uvicorn startup.
    """
    print(f"STORAGE INIT: BASE_DIR is {BASE_DIR}")
    
    # List of directories to create
    # 🌟 NEW: Added RESULTS_DIR to the list
    dirs_to_create = [REVIEWS_DIR, UPLOADS_DIR, STAGING_DIR, RESULTS_DIR]
    
    for directory in dirs_to_create:
        os.makedirs(directory, exist_ok=True)
        print(f"STORAGE INIT: Directory created or exists: {directory}")

# --- Helper Functions for File I/O and Paths ---

# 🌟 NEW: Added the missing function that caused the crash
def get_results_dir() -> str:
    """Returns the path to the directory where final processed results (e.g., CSV) are stored."""
    # Ensure the directory exists (optional, as init_storage should cover it, but safer)
    os.makedirs(RESULTS_DIR, exist_ok=True)
    return RESULTS_DIR

def job_paths(job_id: str) -> Dict[str, str]:
    """
    Generates a dictionary of all relevant file paths for a given job ID.
    This helps standardize file naming across services.
    """
    return {
        "job_id": job_id,
        # CRITICAL FIX: Add the UPLOADS_DIR to the returned dictionary.
        # This resolves the KeyError 'uploads_dir' in processor.py's convert_and_stage function.
        "uploads_dir": UPLOADS_DIR, 
        
        # Path for the review status JSON (e.g., storage/reviews/{id}.review.json)
        "review_json": os.path.join(REVIEWS_DIR, f"{job_id}.review.json"),
        # Path for the staged Parquet file (e.g., storage/staging/{id}.parquet)
        "staged_parquet": os.path.join(STAGING_DIR, f"{job_id}.parquet"),
        # You can optionally add the final CSV path here for convenience
        "final_csv": os.path.join(RESULTS_DIR, f"{job_id}_transformed.csv")
    }

async def save_upload(job_id: str, file: UploadFile) -> str:
    """
    Saves the content of the uploaded file to the UPLOADS_DIR.
    """
    # Create a unique filename using the job_id and the original filename extension
    # Example: {job_id}_{original_filename}.csv
    file_extension = os.path.splitext(file.filename)[1] if file.filename else ".dat"
    saved_filename = f"{job_id}_{file.filename}"
    upload_path = os.path.join(UPLOADS_DIR, saved_filename)

    # Stream the file content to disk
    try:
        # Use 'wb' for writing binary content
        with open(upload_path, 'wb') as f:
            # Read chunks asynchronously until the file stream is exhausted
            while True:
                # Read up to 1MB chunk
                chunk = await file.read(1024 * 1024) 
                if not chunk:
                    break
                f.write(chunk)
        print(f"DEBUG STORAGE: Successfully saved upload to {upload_path}")
        return upload_path
    except Exception as e:
        # Reraise the exception for the calling function to handle (e.g., in ingest route)
        print(f"ERROR STORAGE: Failed to save file {file.filename}: {e}")
        raise

def write_json(filepath: str, data: Any):
    """Writes a dictionary to a JSON file."""
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=4)

def read_json(filepath: str) -> Any:
    """Reads a dictionary from a JSON file."""
    with open(filepath, 'r') as f:
        return json.load(f)

def get_all_job_ids() -> List[str]:
    """
    Scans the reviews directory to retrieve all recorded job IDs.
    """
    job_ids = []
    # Loop through all files in the reviews directory
    for filename in os.listdir(REVIEWS_DIR):
        # We only care about files ending in '.review.json'
        if filename.endswith(".review.json"):
            # Extract the job_id part (everything before the first dot)
            job_id = filename.split('.')[0]
            job_ids.append(job_id)
    return job_ids