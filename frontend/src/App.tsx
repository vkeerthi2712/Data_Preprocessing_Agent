import React from 'react';
import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom';

// --- Page Imports from separate files ---
// NOTE: The imports now include the .tsx extension to resolve compilation errors.
import Dashboard from './pages/Dashboard.tsx';
import Ingest from './pages/Ingest.tsx';
import ActionPlan from './pages/ActionPlan.tsx';
import Review from './pages/Review.tsx';

// --- Header Component ---
// Keeping Header here as it's part of the main application layout wrapper.
const Header: React.FC = () => {
    // Tailwind classes applied via inline style object for link interactions
    const linkStyle: React.CSSProperties = {
        color: 'white',
        marginRight: '1.5rem',
        textDecoration: 'none',
        padding: '0.5rem 0.75rem',
        borderRadius: '0.375rem', // rounded-md
        transition: 'background-color 0.2s',
        whiteSpace: 'nowrap'
    };

    const handleMouseOver = (e: React.MouseEvent<HTMLAnchorElement>) => {
        e.currentTarget.style.backgroundColor = '#4b5563'; // Tailwind gray-600 equivalent
    };

    const handleMouseOut = (e: React.MouseEvent<HTMLAnchorElement>) => {
        e.currentTarget.style.backgroundColor = 'transparent';
    };

    return (
        <header style={{
            backgroundColor: '#1f2937', // Tailwind gray-800
            padding: '1rem 2rem', 
            color: 'white',
            display: 'flex',
            alignItems: 'center',
            boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -2px rgba(0, 0, 0, 0.1)',
            fontFamily: 'Inter, sans-serif'
        }}>
            <div style={{ fontSize: '1.5rem', fontWeight: '700', letterSpacing: '0.05em' }}>
                Data Agent Preprocessor
            </div>

            <nav style={{ marginLeft: 'auto', display: 'flex', gap: '0.5rem' }}>
                <Link to="/" style={linkStyle} onMouseOver={handleMouseOver} onMouseOut={handleMouseOut}>
                    Dashboard
                </Link>
                <Link to="/ingest" style={linkStyle} onMouseOver={handleMouseOver} onMouseOut={handleMouseOut}>
                    Ingest
                </Link>
                <Link to="/action-plan" style={linkStyle} onMouseOver={handleMouseOver} onMouseOut={handleMouseOut}>
                    Action Plan
                </Link>
                <Link to="/review" style={{ ...linkStyle, marginRight: 0 }} onMouseOver={handleMouseOver} onMouseOut={handleMouseOut}>
                    Review
                </Link>
            </nav>
        </header>
    );
};

/**
 * App component manages the main layout and client-side routing using react-router-dom.
 */
function App() {
    return (
        // The Router component provides the necessary context for Link and Route
        <Router>
            <div className="min-h-screen bg-gray-50">
                <Header />
                <main className="p-0 font-sans">
                    <Routes>
                        {/* Default route (homepage) */}
                        <Route path="/" element={<Dashboard />} />

                        {/* Application routes, importing logic from separate files */}
                        <Route path="/ingest" element={<Ingest />} />
                        <Route path="/action-plan/:job_id" element={<ActionPlan />} />
                        <Route path="/review" element={<Review />} />

                        {/* Fallback route for 404 pages */}
                        <Route path="*" element={
                            <div className="flex flex-col items-center justify-center p-20 min-h-[80vh]">
                                <h1 className="text-6xl font-extrabold text-indigo-600 mb-4">404</h1>
                                <p className="text-xl text-gray-700">Page Not Found</p>
                                <Link to="/" className="mt-8 text-lg text-white bg-indigo-500 hover:bg-indigo-600 px-6 py-3 rounded-lg shadow-md transition duration-200">
                                    Go to Dashboard
                                </Link>
                            </div>
                        } />
                    </Routes>
                </main>
            </div>
        </Router>
    );
}

export default App;
