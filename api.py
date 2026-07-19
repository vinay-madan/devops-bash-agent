"""Optional REST wrapper so CI/CD pipelines and monitors can query the agent.

Run:  uvicorn api:app --host 0.0.0.0 --port 8000
Note: results are kept in process memory; use Redis or a DB in production.
"""

from __future__ import annotations

import uuid

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel

load_dotenv()

from agent.core import build_agent  # noqa: E402

app = FastAPI(title="DevOps AI Agent API", version="1.0.0")
_agent = build_agent(with_memory=False)
_jobs: dict[str, dict] = {}


class QueryRequest(BaseModel):
    query: str


class QueryResponse(BaseModel):
    job_id: str
    status: str
    result: str | None = None


def _execute(job_id: str, query: str) -> None:
    try:
        result = _agent.invoke({"messages": [("user", query)]})
        _jobs[job_id] = {"status": "complete", "result": result["messages"][-1].content}
    except Exception as exc:
        _jobs[job_id] = {"status": "failed", "result": str(exc)}


@app.post("/query", response_model=QueryResponse)
async def submit(
    request: QueryRequest, background_tasks: BackgroundTasks
) -> QueryResponse:
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {"status": "running", "result": None}
    background_tasks.add_task(_execute, job_id, request.query)
    return QueryResponse(job_id=job_id, status="running")


@app.get("/query/{job_id}", response_model=QueryResponse)
async def poll(job_id: str) -> QueryResponse:
    job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return QueryResponse(job_id=job_id, **job)
