import React, { useState, useEffect, useCallback } from 'react';
import { Download, Loader2, RefreshCw, XCircle, Clock } from 'lucide-react';

// Use the API prefix as defined in app/main.py
const API_BASE_URL = 'http://127.0.0.1:8000';
const REVIEW_API_PREFIX = '/review';

// Define the shape of the job status item for TypeScript
interface JobStatus {
    job_id: string; // Snake case to match backend
    filename: string; // Snake case to match backend (renamed from fileName)
    status: 'pending_review' | 'processing' | 'completed' | 'failed' | 'approved' | 'rejected';
    created_at: string; // When the job was created
    progress: number; // 0 to 100
    notes?: string;
    // The backend will now return 'result_csv_path' which the front-end doesn't need to see, 
    // but we keep the interface general for the data fetch.
}

const Review: React.FC = () => {
    const [jobs, setJobs] = useState<JobStatus[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    const fetchJobs = useCallback(async () => {
        setIsLoading(true);
        setError(null);
        
        try {
            // FIX: Pointing to the correct backend route: /review/jobs
            const response = await fetch(`${API_BASE_URL}${REVIEW_API_PREFIX}/jobs`); 
            
            if (!response.ok) {
                // If the error is the 404 Not Found due to server config, catch it explicitly
                if (response.status === 404) {
                    throw new Error("API endpoint not found. Ensure the '/review/jobs' route is defined and included in app/main.py.");
                }
                throw new Error(`Failed to fetch job status: ${response.status} ${response.statusText}`);
            }
            
            const fetchedJobs: JobStatus[] = await response.json();
            
            // Format data for display
            const formattedJobs = fetchedJobs.map(job => ({
                ...job,
                // Ensure progress is always a number (default to 0)
                progress: job.progress ?? 0,
                // Ensure filename is present (use job_id as fallback if missing)
                filename: job.filename ?? `job_${job.job_id}`
            }));
            
            setJobs(formattedJobs);

        } catch (e: any) {
            console.error('Error fetching job data:', e.message);
            setError(`Could not connect to the job monitoring service: ${e.message}`);
        } finally {
            setIsLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchJobs();
        // Set up polling for job status (e.g., every 3 seconds)
        const intervalId = setInterval(fetchJobs, 3000); 
        return () => clearInterval(intervalId); // Cleanup on unmount
    }, [fetchJobs]);

    const getStatusClasses = (status: JobStatus['status']) => {
        switch (status) {
            case 'completed': 
            case 'approved': 
                return 'bg-green-100 text-green-800 border-green-300';
            case 'processing': 
                return 'bg-blue-100 text-blue-800 animate-pulse border-blue-300';
            case 'failed': 
            case 'rejected':
                return 'bg-red-100 text-red-800 border-red-300';
            case 'pending_review': 
            default: 
                return 'bg-gray-100 text-gray-800 border-gray-300';
        }
    };
    
    const handleDownload = async (jobId: string, filename: string) => {
        // Target the new download route: /review/jobs/download/{jobId}
        const downloadUrl = `${API_BASE_URL}${REVIEW_API_PREFIX}/jobs/download/${jobId}`; 
        
        try {
            const response = await fetch(downloadUrl);

            if (!response.ok) {
                const errorText = await response.text();
                let errorMessage = `Download failed for job ${jobId}.`;
                try {
                    const errorJson = JSON.parse(errorText);
                    errorMessage = errorJson.detail || errorMessage;
                } catch {
                    errorMessage = errorText;
                }
                throw new Error(errorMessage);
            }

            // Create a blob from the response and trigger download
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            // 🌟 FIX: Use .csv extension since the backend now saves and serves the CSV file
            // Note: The backend will handle reading the result_csv_path from the job data
            a.download = filename.replace(/\.\w+$/, '_transformed.csv'); 
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        } catch (e: any) {
            console.error('Download error:', e.message);
            // Simple visual feedback for error
            console.log(`Download failed: ${e.message}`); 
            // Set a temporary error state for the user
            setError(`Download failed: ${e.message}. Check console for details.`);
        }
    };

    if (isLoading && jobs.length === 0 && !error) {
        return (
            <div className="p-10 flex flex-col justify-center items-center h-[50vh]">
                <Loader2 className="h-12 w-12 text-indigo-600 animate-spin mb-4" />
                <p className="text-xl text-gray-600">Loading Job Status...</p>
            </div>
        );
    }
    
    return (
        <div className="p-4 sm:p-10 max-w-7xl mx-auto font-inter">
            <h1 className="text-3xl font-extrabold text-gray-800 mb-2 border-b-4 border-indigo-200 pb-2">
                Job Review and Export
            </h1>
            <p className="text-gray-600 mb-8">
                Monitor the status of all data preprocessing jobs. Jobs marked as **Completed** are ready for download.
            </p>

            {/* Error Message Display */}
            {error && (
                <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded-md relative mb-6" role="alert">
                    <strong className="font-bold mr-2">Connection Error:</strong>
                    <span className="block sm:inline">{error}</span>
                    <button onClick={fetchJobs} className="ml-4 text-sm font-semibold hover:text-red-900 transition flex items-center float-right">
                        <RefreshCw className="w-4 h-4 mr-1" /> Retry
                    </button>
                </div>
            )}
            
            <div className="bg-white shadow-xl rounded-xl overflow-hidden border border-gray-100">
                <table className="min-w-full divide-y divide-gray-200">
                    <thead className="bg-gray-50">
                        <tr>
                            <th className="px-3 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">File Name</th>
                            <th className="hidden sm:table-cell px-3 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Job ID</th>
                            <th className="px-3 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Status</th>
                            <th className="hidden md:table-cell px-3 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Progress</th>
                            <th className="px-3 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Action</th>
                        </tr>
                    </thead>
                    <tbody className="bg-white divide-y divide-gray-200">
                        {jobs.map((job) => (
                            <tr key={job.job_id} className="hover:bg-indigo-50/50 transition duration-150">
                                <td className="px-3 sm:px-6 py-4 whitespace-nowrap text-sm font-semibold text-gray-900 truncate max-w-xs">{job.filename}</td>
                                <td className="hidden sm:table-cell px-3 sm:px-6 py-4 whitespace-nowrap text-xs text-gray-500">{job.job_id.substring(0, 8)}...</td>
                                <td className="px-3 sm:px-6 py-4 whitespace-nowrap">
                                    <span className={`px-3 py-1 inline-flex text-xs leading-5 font-bold rounded-full border ${getStatusClasses(job.status)}`}>
                                        {job.status.charAt(0).toUpperCase() + job.status.slice(1).replace('_', ' ')}
                                    </span>
                                </td>
                                <td className="hidden md:table-cell px-3 sm:px-6 py-4 whitespace-nowrap">
                                    <div className="flex items-center space-x-2 w-32">
                                        <div className="w-full bg-gray-200 rounded-full h-2">
                                            <div 
                                                className={`h-2 rounded-full transition-all duration-500 ${job.status === 'completed' || job.status === 'approved' ? 'bg-green-600' : job.status === 'processing' ? 'bg-blue-600' : job.status === 'failed' || job.status === 'rejected' ? 'bg-red-600' : 'bg-gray-400'}`} 
                                                style={{ width: `${job.progress}%` }}
                                            ></div>
                                        </div>
                                        <span className="text-xs text-gray-600 font-medium w-8 text-right">{Math.round(job.progress)}%</span>
                                    </div>
                                </td>
                                <td className="px-3 sm:px-6 py-4 whitespace-nowrap text-sm font-medium">
                                    {job.status === 'completed' || job.status === 'approved' ? (
                                        <button 
                                            onClick={() => handleDownload(job.job_id, job.filename)}
                                            className="inline-flex items-center px-3 py-1 border border-transparent text-xs font-medium rounded-md shadow-sm text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 transition-all"
                                        >
                                            <Download className="w-4 h-4 mr-1" />
                                            Download CSV
                                        </button>
                                    ) : job.status === 'processing' ? (
                                        <div className="flex items-center text-blue-600 font-medium">
                                            <Loader2 className="w-4 h-4 mr-1 animate-spin" /> Processing
                                        </div>
                                    ) : job.status === 'failed' || job.status === 'rejected' ? (
                                        <div className="flex items-center text-red-600 font-medium">
                                            <XCircle className="w-4 h-4 mr-1" /> Failed
                                        </div>
                                    ) : (
                                        <div className="flex items-center text-gray-500 font-medium">
                                            <Clock className="w-4 h-4 mr-1" /> Pending Review
                                        </div>
                                    )}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
                {jobs.length === 0 && !isLoading && !error && (
                    <div className="p-10 text-center text-gray-500 bg-gray-50 rounded-b-xl">
                        <p className="text-lg">No preprocessing jobs found.</p>
                        <p className="text-sm mt-1">Upload a file on the Ingest page and execute an action plan to start monitoring here.</p>
                    </div>
                )}
            </div>
            {jobs.length > 0 && (
                <div className="mt-4 text-sm text-gray-500">
                    The job status updates automatically every 3 seconds.
                </div>
            )}
        </div>
    );
};

export default Review;
