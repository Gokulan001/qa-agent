import asyncio, json, os

from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from app.auth import require_api_key
from app.graph import build_graph, set_graph
from app.models.enums import HumanReviewAction
from app.persistence.checkpointing import open_checkpointer
from app.persistence.database import init_db
from app.persistence.storage import load_screenshot
from app.persistence.run_repository import get_run, list_runs, count_by_status
from app.persistence.mappers import record_to_summary, record_to_detail
from app.startup import check_production_config, single_instance_guard
from app.service import (
    JiraNotPossible, ReplayNotPossible, ResumeNotPossible, recover_orphaned_runs, replay_run, resume_failed_run,
    resume_run, retry_jira_ticket, start_run,
)
from app.streaming.event_bus import get_channel


load_dotenv()

SSE_KEEPALIVE_SECONDS = 15


class Instruction(BaseModel):
    user_instruction: str
    demo_scenario: str | None = None


class ReviewDecision(BaseModel):
    action: HumanReviewAction
    comments: str | None = None
    new_instruction: str | None = None


class ReplayRequest(BaseModel):
    from_stage: Literal["execution", "analysis"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    check_production_config()
    async with single_instance_guard():
        init_db()
        async with open_checkpointer() as checkpointer:
            set_graph(build_graph(checkpointer=checkpointer))
            try:
                await recover_orphaned_runs()
            except Exception as error:  # never block startup because of the sweep
                print(f"[Startup] Orphan sweep failed: {error}")
            yield


# Every route except /health needs the API key when QA_API_KEY is set (see app/auth.py)
app = FastAPI(lifespan=lifespan, dependencies=[Depends(require_api_key)])


def cors_origins() -> list[str]:
    """Dashboard addresses allowed to call this API: CORS_ORIGINS (comma separated), else the local dashboard."""
    configured = [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
    return configured or ["http://localhost:3001", "http://127.0.0.1:3001"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok", "version": os.getenv("GIT_SHA", "dev")}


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


@app.post("/runs/{run_id}/resume")
async def resume_from_checkpoint(run_id: str):
    """Retry a run that stopped with an Agent error, from the node that stopped."""
    if get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="Run not found")
    try:
        await resume_failed_run(run_id)
    except ResumeNotPossible as error:
        raise HTTPException(status_code=409, detail=str(error))
    return {"ok": True}


@app.post("/runs/{run_id}/replay")
async def replay_from_stage(run_id: str, body: ReplayRequest):
    """Start a new run from a saved stage of this run: the same plan again, or a new analysis of the saved result."""
    if get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="Run not found")
    try:
        new_run_id = await replay_run(run_id, body.from_stage)
    except ReplayNotPossible as error:
        raise HTTPException(status_code=409, detail=str(error))
    return {"run_id": new_run_id}


@app.post("/runs/{run_id}/jira")
async def create_jira_ticket(run_id: str):
    """Try again to create the Jira ticket of a run whose first attempt failed."""
    if get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="Run not found")
    try:
        return await retry_jira_ticket(run_id)
    except JiraNotPossible as error:
        raise HTTPException(status_code=409, detail=str(error))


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
async def get_artifact(run_id: str, artifact_id: str):
    record = get_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found")

    evidence = (record.detail_json or {}).get("evidence") or {}
    # Find the screenshot whose artifact_id matches, return its image from storage or disk
    for shot in evidence.get("screenshots", []):
        if shot["artifact_id"] == artifact_id:
            image = await asyncio.to_thread(load_screenshot, shot["file_path"])
            if image is None:
                raise HTTPException(status_code=404, detail="Screenshot file not found")
            return Response(content=image, media_type="image/png")

    raise HTTPException(status_code=404, detail="Artifact not found")


@app.get("/runs/{run_id}/stream")
async def stream_run(run_id: str):
    channel = get_channel(run_id)
    if channel is None:
        raise HTTPException(status_code=404, detail="No active stream for this run")
    
    async def event_generator():
        print(f"[SSE] Client connected to stream for run {run_id}")

        while True:
            try:
                event = await asyncio.wait_for(channel.get(), SSE_KEEPALIVE_SECONDS)
            except asyncio.TimeoutError:
                # A comment line that clients ignore. Proxies such as Cloudflare close a stream that is silent for ~100 s.
                yield ": keepalive\n\n"
                continue
            payload = json.dumps(event)
            print(f"[SSE] Sending to client: {payload}")
            yield f"data: {payload}\n\n"
            if event.get("type") == "done":
                print(f"[SSE] Done sentinel sent — closing stream for run {run_id}")
                break
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )
