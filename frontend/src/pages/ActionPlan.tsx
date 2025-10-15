import React, { useState, useEffect } from 'react';
import { Link, useParams, useNavigate } from 'react-router-dom';
import { Loader2 } from 'lucide-react';

// Define the shape of a single step
interface PlanStep {
    // The backend's step object will be saved with a temporary ID for tracking
    id: number; // Added to ensure a stable unique key for selection
    name: string; // The action name (e.g., 'trim_strings')
    params: any; // Parameters for the action
    reason: string;
    description: string;
    status?: string; // Optional status for display
}

// Define the shape of the full response object
interface PlanResponse {
    job_id: string;
    filename: string;
    status: string;
    created_at: string;
    message: string;
    schema: any; 
    summary: any; 
    suggested_steps: Omit<PlanStep, 'id'>[]; // Agent returns steps without a client-side ID initially
    steps_accepted: PlanStep[];
    steps_rejected: PlanStep[];
}

// Define API Base URL
const API_BASE_URL = 'http://127.0.0.1:8000';
// Define the new execution body shape to send selected steps
interface ExecutionRequest {
    steps: PlanStep[];
}

const ActionPlan: React.FC = () => {
    const { job_id } = useParams<{ job_id: string }>(); 
    const navigate = useNavigate();

    const [fullPlan, setFullPlan] = useState<PlanResponse | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [isExecuting, setIsExecuting] = useState(false); 
    // New state to manage selected steps by their generated ID
    const [selectedStepIds, setSelectedStepIds] = useState<Set<number>>(new Set());
    // New state to hold steps with client-side IDs for stable selection
    const [stepsWithIds, setStepsWithIds] = useState<PlanStep[]>([]);


    // Function to toggle step selection
    const toggleStepSelection = (stepId: number) => {
        setSelectedStepIds(prev => {
            const newSet = new Set(prev);
            if (newSet.has(stepId)) {
                newSet.delete(stepId);
            } else {
                newSet.add(stepId);
            }
            return newSet;
        });
    };

    // Effect to fetch the plan
    useEffect(() => {
        if (!job_id) {
            setError("Error: No job ID found in the URL. Please upload a file first.");
            setIsLoading(false);
            return;
        }

        const fetchPlan = async () => {
            setIsLoading(true);
            setError(null);

            try {
                const fullUrl = `${API_BASE_URL}/ingest/plan/${job_id}`;
                const response = await fetch(fullUrl);

                if (!response.ok) {
                    let errorMessage = `Failed to fetch plan (HTTP ${response.status}).`;
                    try {
                        const errorData = await response.json();
                        errorMessage = errorData.detail || errorMessage; 
                    } catch (e) { /* ignore non-JSON error */ }
                    throw new Error(errorMessage);
                }

                const data: PlanResponse = await response.json();
                
                // 🌟 FIX: Add stable, client-side IDs and auto-select all steps
                const initialSteps: PlanStep[] = data.suggested_steps.map((step, index) => ({
                    ...step,
                    // Use index + 1 as a simple, stable ID since the backend doesn't provide one
                    id: index + 1, 
                    // Use 'action' for the PlanStep's name/action field
                    action: step.name || step.action, 
                }));
                
                setStepsWithIds(initialSteps);
                // Auto-select all steps initially
                setSelectedStepIds(new Set(initialSteps.map(s => s.id)));
                
                setFullPlan(data); 
                
            } catch (err) {
                const message = err instanceof Error ? err.message : "An unknown error occurred.";
                setError(`Failed to fetch action plan for job ${job_id}: ${message}`);
            } finally {
                setIsLoading(false);
            }
        };

        fetchPlan();
    }, [job_id]);

    // Function for executing the plan (now sending selected steps)
    const handleExecutePlan = async () => {
        if (!job_id) return;

        setIsExecuting(true);
        setError(null);
        
        try {
            const executeUrl = `${API_BASE_URL}/ingest/execute/${job_id}`;
            
            // 🌟 FIX: Filter the stepsWithIds to only include the ones in selectedStepIds
            const selectedStepsForExecution: PlanStep[] = stepsWithIds
                .filter(step => selectedStepIds.has(step.id))
                .map(({ id, status, ...rest }) => ({ ...rest, status: 'accepted' })); // Clean up unnecessary client-side fields (id) and set status

            if (selectedStepsForExecution.length === 0) {
                throw new Error("No steps were selected for execution. Please select at least one step.");
            }

            console.log(`Attempting to execute plan for Job ID: ${job_id}. Steps:`, selectedStepsForExecution);

            const requestBody: ExecutionRequest = { steps: selectedStepsForExecution };

            const response = await fetch(executeUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(requestBody)
            });

            if (!response.ok) {
                let errorMessage = `Execution trigger failed (HTTP ${response.status}).`;
                const errorData = await response.json();
                errorMessage = errorData.detail || errorMessage;
                throw new Error(errorMessage);
            }

            // Success: Redirect to the review page to monitor the job status
            navigate('/review');

        } catch (err) {
            const message = err instanceof Error ? err.message : "An unknown error occurred.";
            setError(`Failed to execute action plan: ${message}`);
        } finally {
            setIsExecuting(false);
        }
    };
    
    // Use the state array for rendering
    const stepsToRender = stepsWithIds;

    // Helper function to safely process status (unchanged)
    const getStatusDisplay = (status?: string) => {
        const defaultStatus = 'Ready';
        const lowerStatus = (status || defaultStatus).toLowerCase();

        switch (lowerStatus) {
            case 'ready':
            case 'suggested':
            case 'initial':
                return { text: 'Ready', colorClasses: 'bg-green-100 text-green-800' };
            case 'executing':
            case 'inprogress':
            case 'running':
                return { text: 'In Progress', colorClasses: 'bg-blue-100 text-blue-800' };
            case 'pending':
                return { text: 'Pending', colorClasses: 'bg-yellow-100 text-yellow-800' };
            case 'skipped':
            case 'rejected':
                return { text: 'Skipped', colorClasses: 'bg-red-100 text-red-800' };
            case 'complete':
            case 'done':
            case 'finished':
                return { text: 'Complete', colorClasses: 'bg-indigo-100 text-indigo-800' };
            default:
                return { 
                    text: lowerStatus.charAt(0).toUpperCase() + lowerStatus.slice(1), 
                    colorClasses: 'bg-gray-100 text-gray-800' 
                };
        }
    };

    // --- Conditional Rendering ---
    if (isLoading) {
        return (
            <div className="p-10 flex justify-center items-center h-[50vh]">
                <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-indigo-600 mr-4"></div>
                <p className="text-xl text-gray-600">Generating Agent Plan for Job **{job_id}**...</p>
            </div>
        );
    }

    if (error && !isExecuting) { // Only show error if not actively executing (execution error shows up later)
        return (
            <div className="p-10 max-w-5xl mx-auto">
                <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative" role="alert">
                    <strong className="font-bold">Error!</strong>
                    <span className="block sm:inline ml-2">{error}</span>
                </div>
                <div className="mt-4 flex justify-end">
                    <Link 
                        to="/ingest" 
                        className="text-indigo-600 hover:text-indigo-800 font-medium"
                    >
                        &larr; Go back to Ingestion
                    </Link>
                </div>
            </div>
        );
    }
    
    if (!fullPlan) {
        return <div className="p-10 text-center">Plan data is unexpectedly empty after successful load.</div>;
    }


    return (
        <div className="p-10 max-w-5xl mx-auto font-inter">
            <h1 className="text-3xl font-bold text-gray-800 mb-6 border-b pb-2">
                Agent Action and Transformation Plan
            </h1>
            <p className="text-gray-600 mb-8">
                The agent has analyzed the ingested data (Job ID: **{job_id}**) and proposed the following steps to clean and transform it.
                Review the plan and use the **checkboxes to select** the steps you wish to execute.
            </p>
            
            {/* Error message for execution */}
            {error && (
                <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative mb-6" role="alert">
                    <strong className="font-bold">Execution Error:</strong>
                    <span className="block sm:inline ml-2">{error}</span>
                </div>
            )}

            <div className="bg-white shadow-lg rounded-xl overflow-hidden mb-8">
                <div className="p-6">
                    <h2 className="text-xl font-semibold text-indigo-700 mb-4">Proposed Steps</h2>
                    <ul className="divide-y divide-gray-200">
                        {stepsToRender.length === 0 ? (
                            <li className="py-4 text-gray-500">
                                The agent did not suggest any preprocessing steps for this dataset.
                            </li>
                        ) : (
                            // Map and render the steps
                            stepsToRender.map((step, index) => {
                                const statusDisplay = getStatusDisplay(step.status);
                                const isReady = statusDisplay.text === 'Ready';

                                return (
                                    <li key={step.id} className={`py-4 flex items-center justify-between space-x-4 transition duration-150 ${
                                        selectedStepIds.has(step.id) && isReady ? 'bg-indigo-50/50' : ''
                                    }`}>
                                        
                                        {/* Checkbox and Step Details */}
                                        <div className="flex items-start space-x-4 flex-1 min-w-0">
                                            {/* 🌟 NEW: Checkbox for selection */}
                                            <input
                                                id={`step-${step.id}`}
                                                name={`step-${step.id}`}
                                                type="checkbox"
                                                checked={selectedStepIds.has(step.id)}
                                                onChange={() => toggleStepSelection(step.id)}
                                                disabled={isExecuting}
                                                className="mt-1 h-5 w-5 text-indigo-600 border-gray-300 rounded focus:ring-indigo-500"
                                            />
                                            
                                            <label htmlFor={`step-${step.id}`} className="flex-1 cursor-pointer">
                                                <p className="text-lg font-medium text-gray-900">{step.name}</p>
                                                <p className="text-sm text-gray-500 mt-1">{step.description}</p>
                                                {/* Hidden Reason for debugging/context */}
                                                <p className="text-xs text-gray-400 mt-1 italic">
                                                    Reason: {step.reason} | Params: {JSON.stringify(step.params)}
                                                </p>
                                            </label>
                                        </div>
                                        
                                        {/* Status Tag (uses the robust helper function) */}
                                        <span className={`inline-flex items-center px-3 py-1.5 rounded-full text-xs font-medium ${
                                            statusDisplay.colorClasses
                                        } flex-shrink-0`}>
                                            {statusDisplay.text}
                                        </span>
                                    </li>
                                );
                            })
                        )}
                    </ul>
                </div>
            </div>

            <div className="flex justify-between items-center mt-6 p-4 bg-gray-50 rounded-xl shadow-inner border">
                <div className="text-sm font-medium text-gray-600">
                    <p>Total Steps Selected: <span className="text-indigo-600 font-bold">{selectedStepIds.size}</span></p>
                    <p className='mt-1'>*Unselected steps will be skipped during execution.</p>
                </div>
                <div className="flex space-x-4">
                    <button
                        onClick={() => {
                            console.log(`Plan skipped/cancelled for job ${job_id}`);
                            // Navigate to review page (assuming backend handles cancelling the job in the background)
                            navigate('/review'); 
                        }}
                        disabled={isExecuting}
                        className="px-6 py-3 border border-gray-300 text-gray-700 text-lg font-semibold rounded-lg shadow-sm hover:bg-gray-100 transition duration-150 disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                        Skip & Cancel Job
                    </button>
                    <button
                        onClick={handleExecutePlan}
                        disabled={isExecuting || selectedStepIds.size === 0}
                        className={`inline-flex items-center px-8 py-3 text-lg font-semibold rounded-lg shadow-xl transition duration-150 transform hover:scale-[1.01] ${isExecuting || selectedStepIds.size === 0 ? 'bg-indigo-400 cursor-not-allowed' : 'bg-indigo-600 text-white hover:bg-indigo-700'}`}
                    >
                        {isExecuting ? (
                            <>
                                <Loader2 className="w-5 h-5 mr-2 animate-spin" />
                                Executing...
                            </>
                        ) : (
                            'Confirm & Execute Selected'
                        )}
                    </button>
                </div>
            </div>
        </div>
    );
};

export default ActionPlan;