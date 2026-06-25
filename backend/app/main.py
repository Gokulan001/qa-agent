from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from app.graph import build_graph, set_graph
from app.models.enums import HumanReviewAction
from app.persistence.database import init_db
from app.persistence.run_repository import get_run, list_runs, count_by_status
from app.persistence.mappers import record_to_summary, record_to_detail
from app.service import resume_run, start_run


load_dotenv()


class Instruction(BaseModel):
    user_instruction: str
    demo_scenario: str | None = None


class ReviewDecision(BaseModel):
    action: HumanReviewAction
    comments: str | None = None
    new_instruction: str | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    async with AsyncSqliteSaver.from_conn_string("checkpoints.db") as saver:
        set_graph(build_graph(checkpointer=saver))
        yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3001", "http://127.0.0.1:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/run")
async def run(instruction: Instruction):
    run_id = start_run(instruction.user_instruction, demo_scenario=instruction.demo_scenario)
    return {"run_id": run_id}


@app.get("/runs")
def get_runs():
    return [record_to_summary(r) for r in list_runs()]


@app.get("/stats")
def get_stats():
    return count_by_status()


@app.get("/runs/{run_id}")
def get_run_detail(run_id: str):
    record = get_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return record_to_detail(record)


@app.post("/runs/{run_id}/decision")
async def submit_decision(run_id: str, body: ReviewDecision):
    if get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="Run not found")
    resume_run(run_id, {
        "action": body.action.value,
        "comments": body.comments,
        "new_instruction": body.new_instruction,
    })
    return {"ok": True}


@app.get("/runs/{run_id}/evidence")
def get_run_evidence(run_id: str):
    record = get_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return record_to_detail(record).evidence


@app.get("/runs/{run_id}/report")
def get_run_report(run_id: str):
    record = get_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return record_to_detail(record).qa_report


@app.get("/runs/{run_id}/artifacts/{artifact_id}")
def get_artifact(run_id: str, artifact_id: str):
    record = get_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found")

    evidence = (record.detail_json or {}).get("evidence") or {}
    # Find the screenshot whose artifact_id matches, return its file from disk
    for shot in evidence.get("screenshots", []):
        if shot["artifact_id"] == artifact_id:
            return FileResponse(shot["file_path"])

    raise HTTPException(status_code=404, detail="Artifact not found")
