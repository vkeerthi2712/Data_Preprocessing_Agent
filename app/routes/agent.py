from fastapi import APIRouter, HTTPException
import pandas as pd
from ..models import PlanRequest, PlanResponse, PlanStep
from ..services.storage import job_paths
from ..services import agent as agent_svc

router = APIRouter()

@router.post("/plan", response_model=PlanResponse)
async def plan(req: PlanRequest):
    p = job_paths(req.job_id)
    try:
        df = pd.read_parquet(p["staged_parquet"])
    except Exception:
        raise HTTPException(404, "Unknown job_id")
    plan = agent_svc.build_plan(df)
    steps = [PlanStep(name=s["name"], description=s["description"], params={}) for s in plan["suggested_steps"]]
    return PlanResponse(job_id=req.job_id, suggested_steps=steps, schema=plan["schema"])
