import os
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.services import storage as storage_svc # Added storage import
from .routes import ingest, agent, review, health

# --- Configuration ---
# Initialize storage directories on startup
storage_svc.init_storage() # Added storage initialization

# --- Application Setup ---
app = FastAPI(title="Bootstrap AI Agent — Data Preprocessing", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"], 
    allow_headers=["*"], 
)

# --- Router Inclusion ---
app.include_router(health.router, prefix="")
app.include_router(ingest.router, prefix="/ingest", tags=["ingest"])
app.include_router(agent.router, prefix="/agent", tags=["agent"])
app.include_router(review.router, prefix="/review", tags=["review"])

# Add a simple root endpoint (optional, for health check)
@app.get("/")
async def root():
    return {"message": "Preprocessing Agent API is running."}
