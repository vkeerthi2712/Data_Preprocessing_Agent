# Bootstrap AI Agent — Data Preprocessing (FastAPI + Pandas + HITL)

This is a minimal, production‑minded starter for an AI‑augmented data preprocessing service with HITL (Human‑in‑the‑loop) review.

## Features
- **Uploads**: CSV, TSV, Excel (.xlsx), JSON (records/array) → staged as Parquet + metadata.
- **Schema Inference**: pandas dtypes → JSON schema (coarse) with nullable hints.
- **Cleaning Plan (AI-ish)**: rule-based heuristics propose steps (type coercion, trimming strings, date parsing, missing handling, z-score outlier flags).
- **Transform**: apply accepted plan to produce curated Parquet + profile summary.
- **HITL Review**: /review/submit → /review/approve|/reject; decisions stored.
- **Simple Queue**: in-process task registry for async-ish runs.
- **Endpoints**: `/ingest/*`, `/agent/*`, `/review/*`, `/health`.
- **Storage Layout**: `app/storage/{uploads,staging,reviews}` (can swap to S3 later).
- **Dockerfile** + `requirements.txt` + `scripts/run.sh`.

> No external LLM dependency; you can later wire your LLM to `services/agent.py` where a rule-based “AI” lives now.

## Quickstart
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# open http://127.0.0.1:8000/docs
```

## cURL Smoke Test
```bash
curl -F "file=@tests/sample_data.csv" http://127.0.0.1:8000/ingest/upload
curl "http://127.0.0.1:8000/ingest/preview?job_id=<JOB_ID_FROM_UPLOAD>"
curl -X POST "http://127.0.0.1:8000/agent/plan" -H "Content-Type: application/json"   -d '{"job_id":"<JOB_ID>"}'
curl -X POST "http://127.0.0.1:8000/ingest/transform" -H "Content-Type: application/json"   -d '{"job_id":"<JOB_ID>", "accepted_steps": ["coerce_types","trim_strings","parse_dates","fill_missing","flag_outliers"]}'
```

## Notes
- This is a bootstrap; extend types, validations, and governance per tenant/RBAC.
- Swap local storage with S3/R2 and replace the in-memory queue with Celery/Redis or AWS SQS/Lambda for scale.
