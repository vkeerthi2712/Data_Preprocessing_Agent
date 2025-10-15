import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom'; // Added useNavigate
import { Loader2, CheckCircle } from 'lucide-react';

// --- Type Definition for Backend Response ---
interface UploadSuccessResponse {
    job_id: string;
    filename: string;
    stored_path: string;
}

// --- API Configuration ---
const API_BASE_URL = 'http://127.0.0.1:8000';
const INGEST_ENDPOINT = '/ingest/upload'; 

const Ingest: React.FC = () => {
    const navigate = useNavigate(); // Hook for programmatic navigation
    const [selectedFile, setSelectedFile] = useState<File | null>(null);
    const [uploadStatus, setUploadStatus] = useState<'idle' | 'uploading' | 'success' | 'error'>('idle');
    const [message, setMessage] = useState('');
    // CRITICAL FIX: State to hold the job ID returned by the backend
    const [jobId, setJobId] = useState<string | null>(null); 

    const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
        if (event.target.files && event.target.files.length > 0) {
            setSelectedFile(event.target.files[0]);
            setUploadStatus('idle');
            setMessage(`File selected: ${event.target.files[0].name}`);
            setJobId(null); // Clear old job ID
        }
    };

    // Implements exponential backoff for API calls
    const fetchWithBackoff = async (url: string, options: RequestInit, maxRetries = 3) => {
        for (let attempt = 0; attempt < maxRetries; attempt++) {
            try {
                const response = await fetch(url, options);
                // If it's a 404, we don't retry, as the endpoint path is fundamentally wrong.
                if (response.status !== 404) {
                    return response;
                }
                return response; 
            } catch (error) {
                if (attempt < maxRetries - 1) {
                    const delay = Math.pow(2, attempt) * 1000 + Math.random() * 1000;
                    console.warn(`Fetch attempt ${attempt + 1} failed. Retrying in ${delay / 1000}s...`);
                    await new Promise(resolve => setTimeout(resolve, delay));
                } else {
                    throw error; // Re-throw the error on the final attempt
                }
            }
        }
        throw new Error('Maximum retries exceeded.');
    };

    const handleUpload = async () => {
        if (!selectedFile) {
            setMessage('Please select a file first.');
            return;
        }

        setUploadStatus('uploading');
        setMessage('Uploading file and generating action plan...');
        setJobId(null); // Reset job ID on new upload attempt

        const formData = new FormData();
        formData.append('file', selectedFile);

        try {
            const fullUrl = `${API_BASE_URL}${INGEST_ENDPOINT}`;
            
            const response = await fetchWithBackoff(fullUrl, {
                method: 'POST',
                body: formData,
            });

            const data: UploadSuccessResponse = await response.json();

            if (response.ok) {
                // CRITICAL FIX: Capture the job_id from the backend response
                setJobId(data.job_id); 
                
                setUploadStatus('success');
                setMessage(`File "${selectedFile.name}" uploaded successfully. Proceed to Action Plan.`);
            } else {
                // Handle HTTP error codes (400, 404, 500, etc.)
                // The 'data' object may contain a 'detail' field from FastAPI
                const statusText = data.detail || response.statusText;
                
                setUploadStatus('error');
                setMessage(`Upload failed: ${statusText} (HTTP ${response.status})`);
            }
        } catch (error) {
            setUploadStatus('error');
            setMessage('Network error: Could not connect to the backend.');
            console.error('Upload error:', error);
        }
    };
    
    // CRITICAL FIX: Programmatic navigation handler to ensure job_id is present
    const handleProceed = () => {
        if (jobId) {
            // Navigate to the ActionPlan route, including the job_id as a URL parameter
            navigate(`/action-plan/${jobId}`);
        } else {
            console.error("Attempted to proceed without a valid jobId.");
            setMessage('Error: Cannot proceed. No job ID generated from upload.');
        }
    }
    
    // Determine button and status display
    let statusDisplay;
    // CRITICAL FIX: buttonDisabled now checks for selectedFile or uploading status
    let buttonDisabled = uploadStatus === 'uploading' || !selectedFile; 
    let uploadButtonText = 'Upload Data & Generate Plan';
    let proceedButtonDisabled = uploadStatus !== 'success' || !jobId;


    if (uploadStatus === 'uploading') {
        uploadButtonText = 'Uploading...';
        statusDisplay = <p className="text-blue-600 font-medium flex items-center"><Loader2 className="w-4 h-4 mr-2 animate-spin" /> {message}</p>;
    } else if (uploadStatus === 'success') {
        uploadButtonText = 'Upload Successful!';
        statusDisplay = <p className="text-green-600 font-medium flex items-center"><CheckCircle className="w-4 h-4 mr-2" /> {message}</p>;
    } else if (uploadStatus === 'error') {
        statusDisplay = <p className="text-red-600 font-medium">{message}</p>;
    } else if (selectedFile) {
        statusDisplay = <p className="text-gray-700 font-medium">Ready to upload: **{selectedFile.name}**</p>;
    } else {
        statusDisplay = <p className="text-gray-500">Please choose a CSV or JSON file to begin.</p>;
    }

    return (
        <div className="p-10 max-w-4xl mx-auto">
            <h1 className="text-3xl font-bold text-gray-800 mb-6 border-b pb-2">
                Data Ingestion
            </h1>
            <p className="text-gray-600 mb-8">
                Select your dataset file (e.g., CSV, JSON) below. Once uploaded, the agent will immediately begin analyzing the data to propose a cleaning and transformation plan.
            </p>

            <div className="bg-white p-8 rounded-xl shadow-lg border border-gray-100 mb-8">
                <div className="mb-6">
                    <label className="block text-sm font-medium text-gray-700 mb-2">Select File</label>
                    <input 
                        type="file" 
                        accept=".csv,.json"
                        onChange={handleFileChange}
                        className="block w-full text-sm text-gray-900 border border-gray-300 rounded-lg cursor-pointer bg-gray-50 p-2"
                    />
                </div>
                
                <div className="mb-6 h-6">
                    {statusDisplay}
                </div>

                <div className="flex justify-end space-x-4">
                    <button
                        onClick={handleUpload}
                        disabled={buttonDisabled}
                        className={`inline-flex items-center px-6 py-3 border border-transparent text-base font-medium rounded-md shadow-sm transition duration-150 
                            ${buttonDisabled ? 'bg-gray-400 cursor-not-allowed' : 'bg-indigo-600 text-white hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500'}`
                        }
                    >
                        {uploadStatus === 'uploading' && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
                        {uploadButtonText}
                    </button>
                    
                    <button
                        onClick={handleProceed}
                        disabled={proceedButtonDisabled}
                        className={`inline-flex items-center px-6 py-3 border border-transparent text-base font-medium rounded-md shadow-sm transition duration-150 
                            ${proceedButtonDisabled ? 'bg-gray-400 text-white cursor-not-allowed' : 'bg-green-500 text-white hover:bg-green-600'}`
                        }
                    >
                        Proceed to Action Plan &rarr;
                    </button>
                </div>
            </div>
        </div>
    );
};

export default Ingest;