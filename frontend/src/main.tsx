// frontend/src/main.tsx

import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App.tsx';
import './index.css'; 

// Check for the root element and render the app
const rootElement = document.getElementById('root');

if (rootElement) {
  ReactDOM.createRoot(rootElement).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>,
  );
} else {
  // Log an error if the root element isn't found, which is a common cause of a blank screen.
  console.error("Failed to find the root element to mount the React application. Ensure 'index.html' contains <div id='root'></div>.");
}
