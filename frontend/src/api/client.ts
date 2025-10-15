// frontend/src/api/client.ts

import axios from 'axios';
import { API_BASE_URL, JobPlan, UploadResponse, TransformResponse } from './types';

// Create a configured Axios instance
const apiClient = axios.create({
    baseURL: API_BASE_URL,
    headers: {
    'Content-Type': 'application/json',
},
});

/**
 * 1. POST /ingest/upload: Uploads a file and stages it for processing.
 */
export const uploadFile = async (file: File): Promise<UploadResponse> => {
    const formData = new FormData();
    formData.append('file', file);

  // Axios automatically sets Content-Type to multipart/form-data for FormData
    const response = await apiClient.post<UploadResponse>('/ingest/upload', formData, {
    headers: {
        'Content-Type': 'multipart/form-data',
    },
});
return response.data;
};

/**
 * 2. POST /agent/plan: Requests the AI agent to analyze the staged data and generate a cleaning plan.
 */
export const generatePlan = async (jobId: string): Promise<JobPlan> => {
  // Simulating an API call to /agent/plan
    const response = await apiClient.post<JobPlan>('/agent/plan', { job_id: jobId });
    return response.data;
};

/**
 * 3. POST /ingest/transform: Executes the cleaning plan based on accepted steps.
 */
export const applyTransform = async (
    jobId: string,
    acceptedSteps: string[]
): Promise<TransformResponse> => {
    const response = await apiClient.post<TransformResponse>('/ingest/transform', {
    job_id: jobId,
    accepted_steps: acceptedSteps,
});
return response.data;
};