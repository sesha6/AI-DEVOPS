from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from starlette.responses import Response
import time

from .ai_service import analyze_ticket
from .config import settings
from .database import create_tables, engine, get_db
from .models import Ticket
from .schemas import AIAnalysis, TicketCreate, TicketOut, TicketStatusUpdate

REQUEST_COUNT = Counter("helpdesk_http_requests_total", "HTTP requests handled by the helpdesk API", ["method", "path", "status"])
REQUEST_LATENCY = Histogram("helpdesk_http_request_duration_seconds", "HTTP request latency in seconds", ["method", "path"])
AI_ANALYSIS_COUNT = Counter("helpdesk_ai_analysis_total", "Ticket AI analysis attempts", ["provider", "result"])


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_tables()
    yield


app = FastAPI(
    title="AI Helpdesk API",
    description="Three-tier IT helpdesk application with AI-assisted ticket triage.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def observe_requests(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    path = request.url.path
    if path != "/metrics":
        REQUEST_COUNT.labels(request.method, path, str(response.status_code)).inc()
        REQUEST_LATENCY.labels(request.method, path).observe(time.perf_counter() - start)
    return response


@app.get("/health/live", tags=["health"])
def liveness():
    return {"status": "alive"}


@app.get("/health/ready", tags=["health"])
def readiness(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "reachable"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/api/v1/tickets", response_model=TicketOut, status_code=status.HTTP_201_CREATED, tags=["tickets"])
def create_ticket(payload: TicketCreate, db: Session = Depends(get_db)):
    ticket = Ticket(**payload.model_dump())
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@app.get("/api/v1/tickets", response_model=list[TicketOut], tags=["tickets"])
def list_tickets(db: Session = Depends(get_db)):
    return db.scalars(select(Ticket).order_by(Ticket.created_at.desc())).all()


@app.get("/api/v1/tickets/{ticket_id}", response_model=TicketOut, tags=["tickets"])
def get_ticket(ticket_id: int, db: Session = Depends(get_db)):
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


@app.post("/api/v1/tickets/{ticket_id}/analyze", response_model=AIAnalysis, tags=["AI assistant"])
def analyze(ticket_id: int, db: Session = Depends(get_db)):
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    try:
        result = analyze_ticket(ticket.title, ticket.description)
    except RuntimeError as exc:
        AI_ANALYSIS_COUNT.labels("openai", "error").inc()
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    ticket.ai_summary = result["summary"]
    ticket.ai_category = result["category"]
    ticket.ai_priority = result["priority"]
    ticket.ai_steps = result["suggested_steps"]
    ticket.ai_provider = result["provider"]
    # AI makes recommendations; it does not overwrite the ticket's operational fields.
    db.commit()
    AI_ANALYSIS_COUNT.labels(result["provider"], "success").inc()
    return {
        "summary": result["summary"],
        "category": result["category"],
        "priority": result["priority"],
        "suggested_steps": result["suggested_steps"],
        "provider": result["provider"],
    }


@app.patch("/api/v1/tickets/{ticket_id}/status", response_model=TicketOut, tags=["tickets"])
def update_status(ticket_id: int, payload: TicketStatusUpdate, db: Session = Depends(get_db)):
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    ticket.status = payload.status
    db.commit()
    db.refresh(ticket)
    return ticket
