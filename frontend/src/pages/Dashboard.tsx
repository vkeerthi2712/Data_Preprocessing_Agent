import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Upload, GitBranch, CheckCircle, Activity, ArrowRight, Loader2, RefreshCw } from 'lucide-react';

// Define the shape of the health response for TypeScript
interface HealthStatus {
    status: 'ok' | 'error' | 'connecting';
    message: string;
}

// Define API Base URL (kept local for file independence)
const API_BASE_URL = 'http://127.0.0.1:8000';

const Dashboard: React.FC = () => {
    // Initialize state with 'connecting' status
    const [health, setHealth] = useState<HealthStatus>({ status: 'connecting', message: 'Connecting to backend...' });

    const checkHealth = async () => {
        setHealth(prev => ({ ...prev, status: 'connecting', message: 'Attempting to reconnect...' }));
        try {
            // Using fetch with retries for robustness
            const maxRetries = 3;
            let lastError: any = null;
            for (let i = 0; i < maxRetries; i++) {
                try {
                    const response = await fetch(`${API_BASE_URL}/health`);
                    
                    if (response.ok) {
                        const result = await response.json();
                        setHealth({
                            status: 'ok',
                            message: `Backend is running successfully. Version: ${result.version || 'Unknown'}.`,
                        });
                        return; // Success, exit function
                    } else {
                        // Backend responded but with an error status (e.g., 500)
                        setHealth({
                            status: 'error',
                            message: `Backend responded with error: ${response.status} ${response.statusText}`,
                        });
                        return; // Exit, treating non-200 as a definitive error
                    }
                } catch (error) {
                    lastError = error;
                    // Exponential backoff before retrying
                    if (i < maxRetries - 1) {
                        await new Promise(resolve => setTimeout(resolve, Math.pow(2, i) * 1000));
                    }
                }
            }
            
            // If all retries failed
            setHealth({
                status: 'error',
                message: `Could not connect to backend server at ${API_BASE_URL} after ${maxRetries} attempts. Error: ${lastError?.message || 'Unknown network error'}. Please ensure your FastAPI server is running.`,
            });
            console.error("Health check failed after retries:", lastError);


        } catch (error) {
            // This catch block handles the final promise rejection if it wasn't caught inside the loop
            setHealth({
                status: 'error',
                message: `A critical error occurred during health check. Please check the console.`,
            });
            console.error("Critical Health check failed:", error);
        }
    };

    useEffect(() => {
        // Initial check and polling setup
        checkHealth();
        // Set up polling (10 seconds)
        const intervalId = setInterval(checkHealth, 10000); 
        return () => clearInterval(intervalId); // Cleanup on unmount
    }, []);

    const workflowSteps = [
        {
            icon: Upload,
            title: '1. Data Ingestion',
            description: 'Upload your raw dataset (CSV, JSON, etc.) to the system for initial analysis.',
            link: '/ingest',
            linkText: 'Go to Ingest',
        },
        {
            icon: GitBranch,
            title: '2. Action Plan Generation',
            description: 'The Agent proposes a step-by-step transformation plan based on the data schema and quality checks.',
            link: '/action-plan',
            linkText: 'View Action Plan',
        },
        {
            icon: CheckCircle,
            title: '3. Review & Validate',
            description: 'Monitor the transformation job status and review the processed, cleaned dataset for final use.',
            link: '/review',
            linkText: 'Review Jobs',
        },
    ];

    // Determine styles based on health status
    let statusColorClass: string;
    let statusBg: string;
    let statusIcon: JSX.Element;

    if (health.status === 'ok') {
        statusColorClass = 'text-green-600';
        statusBg = 'bg-green-50 border-green-200';
        statusIcon = <CheckCircle className="w-6 h-6 text-green-700" />;
    } else if (health.status === 'error') {
        statusColorClass = 'text-red-600';
        statusBg = 'bg-red-50 border-red-200';
        statusIcon = <Activity className="w-6 h-6 text-red-700" />;
    } else { // connecting
        statusColorClass = 'text-blue-600';
        statusBg = 'bg-blue-50 border-blue-200';
        statusIcon = <Loader2 className="w-6 h-6 text-blue-700 animate-spin" />;
    }

    return (
        <div className="p-6 md:p-10 max-w-7xl mx-auto">
            <header className="text-center mb-12">
                <h1 className="text-5xl font-extrabold text-gray-900 mb-4">Welcome to Data Agent Preprocessor</h1>
                <p className="text-xl text-gray-600">
                    The smart workflow tool for automated data cleaning, transformation, and preparation.
                </p>
            </header>

            {/* Workflow Section (MOVED TO TOP) */}
            <section className="mb-12">
                <h2 className="text-3xl font-bold text-gray-800 mb-6 border-b pb-2">The 3-Step Workflow</h2>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
                    {workflowSteps.map((step, index) => (
                        <Link key={index} to={step.link} className="bg-white p-6 rounded-xl shadow-lg border border-gray-100 hover:shadow-2xl transition duration-300 transform hover:-translate-y-1 block">
                            <div className="flex items-center justify-between mb-4">
                                <step.icon className="w-10 h-10 text-indigo-600" />
                                <span className="text-sm font-semibold text-indigo-500 bg-indigo-50 px-3 py-1 rounded-full">Step {index + 1}</span>
                            </div>
                            <h3 className="text-xl font-bold text-gray-900 mb-3">{step.title}</h3>
                            <p className="text-gray-600 mb-4">{step.description}</p>
                            <span className="inline-flex items-center text-indigo-600 font-semibold hover:text-indigo-800 transition duration-150">
                                {step.linkText}
                                <ArrowRight className="w-4 h-4 ml-2" />
                            </span>
                        </Link>
                    ))}
                </div>
            </section>

            {/* System Status Card (MOVED TO BOTTOM) */}
            <div className={`p-6 rounded-xl border shadow-lg mb-12 ${statusBg}`}>
                <h2 className="text-2xl font-semibold text-gray-800 mb-4">Current System Status</h2>
                <div className="flex items-start space-x-4">
                    <div className={`p-3 rounded-full flex-shrink-0 ${health.status === 'ok' ? 'bg-green-100' : health.status === 'error' ? 'bg-red-100' : 'bg-blue-100'}`}>
                        {statusIcon}
                    </div>
                    <div className="flex flex-col flex-grow">
                        <p className="text-lg font-bold text-gray-700">
                            Backend Connection Status: 
                            <span className={`ml-2 font-extrabold ${statusColorClass}`}>
                                {health.status === 'connecting' ? 'CONNECTING...' : health.status.toUpperCase()}
                            </span>
                        </p>
                        <p className={`text-sm mt-1 ${statusColorClass} font-medium`}>
                            {health.message}
                        </p>
                    </div>
                    <button 
                        onClick={checkHealth} 
                        className="p-2 bg-indigo-100 text-indigo-600 rounded-full hover:bg-indigo-200 transition"
                        title="Force Refresh"
                        disabled={health.status === 'connecting'}
                    >
                        <RefreshCw className={`w-5 h-5 ${health.status === 'connecting' ? 'animate-spin' : ''}`} />
                    </button>
                </div>
                <p className="mt-4 text-xs text-gray-500">Checking health status at: {API_BASE_URL}/health</p>
            </div>
        </div>
    );
};

export default Dashboard;