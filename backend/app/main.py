"""FastAPI app: health, batch triage endpoint, and the error-envelope boundary."""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.composition import build_orchestrator
from app.config import get_settings
from app.errors import TriageError
from app.llm.factory import get_llm_provider
from app.observability import configure_logging, request_id_var
from app.streaming.connections import ConnectionManager
from app.streaming.incident import IncidentAggregator
from app.streaming.knowledge import StreamKnowledge
from app.streaming.models import Report
from app.streaming.service import SupportService

logger = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    orchestrator, repo = build_orchestrator(settings)
    app.state.settings = settings
    app.state.orchestrator = orchestrator
    app.state.repo = repo
    # Real-time streaming-support stack.
    try:
        stream_llm = get_llm_provider(settings)
    except Exception:  # phrasing is optional; run without it if misconfigured
        stream_llm = None
    app.state.support = SupportService(
        IncidentAggregator(StreamKnowledge()), ConnectionManager(), stream_llm)
    logger.info("startup provider=%s model=%s", settings.llm_provider, settings.llm_model)
    yield


app = FastAPI(title="Ticket Triage Swarm", version="1.0.0", lifespan=lifespan)
_cors_origins = [o.strip() for o in get_settings().cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = str(uuid.uuid4())
    # Stored on request.state so error handlers can read it even when they run
    # in Starlette's outer middleware (outside this contextvar's scope).
    request.state.request_id = request_id
    token = request_id_var.set(request_id)
    try:
        response = await call_next(request)
    finally:
        request_id_var.reset(token)
    response.headers["X-Request-ID"] = request_id
    return response


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", request_id_var.get())


def _envelope(request: Request, code: str, message: str, status: int,
              details: list | None = None) -> JSONResponse:
    rid = _request_id(request)
    response = JSONResponse(status_code=status, content={"error": {
        "code": code, "message": message, "status": status,
        "request_id": rid, "details": details or [],
    }})
    response.headers["X-Request-ID"] = rid  # set on every error path, incl. 500
    return response


@app.exception_handler(TriageError)
async def _handle_triage_error(request: Request, exc: TriageError):
    return _envelope(request, exc.code, exc.message, exc.http_status, exc.details)


@app.exception_handler(RequestValidationError)
async def _handle_validation(request: Request, exc: RequestValidationError):
    details = [{"field": ".".join(str(p) for p in e["loc"]), "issue": e["msg"]} for e in exc.errors()]
    return _envelope(request, "VALIDATION_ERROR", "Invalid request.", 422, details)


@app.exception_handler(Exception)
async def _handle_unexpected(request: Request, exc: Exception):
    logger.exception("unhandled error request_id=%s", _request_id(request))
    return _envelope(request, "INTERNAL_ERROR", "Something went wrong.", 500)


@app.get("/api/v1/health")
async def health() -> dict:
    return {"status": "ok", "provider": app.state.settings.llm_provider}


@app.post("/api/v1/triage/run")
def run_triage() -> dict:  # sync -> FastAPI runs it in a threadpool, off the event loop
    orchestrator = app.state.orchestrator
    tickets = app.state.repo.get_tickets()
    output = Path(app.state.settings.output_dir) / "triage_report.json"
    report = orchestrator.run_batch(tickets, output_path=output)
    return report.model_dump()


# --------------------------------------------------------------------------- #
# Real-time streaming support (WebSockets + incident correlation)
# --------------------------------------------------------------------------- #

def _support() -> SupportService:
    return app.state.support


@app.get("/api/v1/stream/incidents")
async def list_incidents() -> dict:
    support = _support()
    return {"incidents": [i.public() for i in support.incidents()],
            "stats": support.snapshot()}


@app.post("/api/v1/stream/report")
async def report_issue(report: Report) -> dict:
    reply = await _support().handle_report(report)
    return reply.model_dump()


@app.post("/api/v1/stream/incidents/{incident_id}/resolve")
async def resolve_incident(incident_id: str, body: dict) -> dict:
    message = body.get("message", "This has been resolved. Thanks for your patience!")
    incident = await _support().resolve_incident(incident_id, message)
    if incident is None:
        raise TriageError("Unknown incident id.")
    return incident.public()


@app.post("/api/v1/stream/simulate")
async def simulate_burst(body: dict) -> dict:
    """Fire a burst of viewer reports to show the incident collapse at scale."""
    import random

    support = _support()
    stream_id = body.get("stream_id", "match-final")
    count = int(body.get("count", 5000))
    mix = body.get("mix") or {
        "the stream keeps buffering": 0.6, "audio is out of sync": 0.2,
        "black screen, nothing loads": 0.12, "i can't log in": 0.05,
        "the mascot looks weird": 0.03,
    }
    texts = list(mix.keys())
    weights = list(mix.values())
    for i in range(count):
        text = random.choices(texts, weights=weights, k=1)[0]
        await support.handle_report(
            Report(viewer_id=f"sim-{i}", stream_id=stream_id, text=text),
            phrase=False, announce=False)  # fast path: no LLM, no per-report broadcast
    await support.announce_snapshot()  # one live update to the ops dashboard
    return {"incidents": [i.public() for i in support.incidents()],
            "stats": support.snapshot()}


@app.websocket("/ws/viewer/{viewer_id}")
async def ws_viewer(websocket: WebSocket, viewer_id: str) -> None:
    support = _support()
    await support.connections.connect_viewer(viewer_id, websocket)
    try:
        while True:
            data = await websocket.receive_json()
            reply = await support.handle_report(Report(
                viewer_id=viewer_id, stream_id=data.get("stream_id", "match-final"),
                text=data.get("text", "")))
            await websocket.send_json({"type": "reply", **reply.model_dump()})
    except WebSocketDisconnect:
        support.connections.disconnect_viewer(viewer_id)


@app.websocket("/ws/ops")
async def ws_ops(websocket: WebSocket) -> None:
    support = _support()
    await support.connections.connect_ops(websocket)
    await websocket.send_json({"type": "snapshot",
                               "incidents": [i.public() for i in support.incidents()],
                               "stats": support.snapshot()})
    try:
        while True:
            msg = await websocket.receive_json()
            if msg.get("action") == "resolve":
                await support.resolve_incident(msg["incident_id"],
                                               msg.get("message", "Resolved by ops."))
    except WebSocketDisconnect:
        support.connections.disconnect_ops(websocket)
