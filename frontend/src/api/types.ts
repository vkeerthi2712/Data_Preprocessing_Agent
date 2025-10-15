// frontend/src/api/types.ts

// --- Data Models matching FastAPI/Pandas output ---

export interface JobStep {
    step_id: string;
    description: string;
    category: 'coercion' | 'cleaning' | 'outlier' | 'missing' | 'general';
  proposed: boolean; // True if AI proposed it, False if mandatory setup
}

export interface JobPlan {
    job_id: string;
    status: 'staged' | 'planned' | 'transformed' | 'failed';
    uploaded_filename: string;
    steps: JobStep[];
  // Data preview would be included here or fetched separately
}

export interface UploadResponse {
    job_id: string;
    filename: string;
    message: string;
}

export interface TransformResponse {
    job_id: string;
    status: 'transformed';
    message: string;
  // Final download link for the transformed data
    download_url: string; 
}

// --- API Configuration ---

export const API_BASE_URL = 'http://127.0.0.1:8000'; // **CRITICAL: Ensure this matches your FastAPI host**