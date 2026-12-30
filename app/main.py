import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app.models import ServiceRequest
from app.schemas import (
    RequestCreate,
    RequestListOut,
    RequestOut,
    RequestUpdate,
    TriageIn,
    TriageOut,
)
from app.triage import LLMError, run_triage

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Urban Company Service-Request Intake Service")

STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# Duplicate window in minutes (between 30 and 120, backed by findings.json)
DUPLICATE_WINDOW_MINUTES = int(os.getenv("DUPLICATE_WINDOW_MINUTES", "60"))


def utc_text(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc_text(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")


def normalise(message: str) -> str:
    return " ".join(message.lower().split())


def within_window(a: datetime, b: datetime, minutes: int) -> bool:
    return abs(a - b) <= timedelta(minutes=minutes)


def _to_request_out(row: ServiceRequest) -> RequestOut:
    return RequestOut(
        id=row.id,
        customer_id=row.customer_id,
        message=row.message,
        pin_code=row.pin_code,
        status=row.status,
        created_at=utc_text(row.created_at),
        category=row.category,
        priority=row.priority,
        draft_reply=row.draft_reply,
    )


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/requests", response_model=RequestOut, status_code=201)
def create_request(payload: RequestCreate, db: Session = Depends(get_db)):
    if payload.created_at is not None:
        created_dt = parse_utc_text(payload.created_at)
    else:
        now_utc = datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)
        created_dt = now_utc

    norm_msg = normalise(payload.message)
    existing_for_customer = (
        db.query(ServiceRequest)
        .filter(ServiceRequest.customer_id == payload.customer_id)
        .all()
    )

    for item in existing_for_customer:
        if normalise(item.message) == norm_msg and within_window(
            created_dt, item.created_at, DUPLICATE_WINDOW_MINUTES
        ):
            raise HTTPException(status_code=400, detail="duplicate_request")

    record = ServiceRequest(
        customer_id=payload.customer_id,
        message=payload.message,
        pin_code=payload.pin_code,
        status="open",
        created_at=created_dt,
        category=None,
        priority=None,
        draft_reply=None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _to_request_out(record)


@app.get("/requests", response_model=RequestListOut)
def list_requests(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    total = db.query(ServiceRequest).count()
    rows = (
        db.query(ServiceRequest)
        .order_by(desc(ServiceRequest.created_at), desc(ServiceRequest.id))
        .offset(offset)
        .limit(limit)
        .all()
    )
    return RequestListOut(total=total, items=[_to_request_out(r) for r in rows])


@app.get("/requests/{request_id}", response_model=RequestOut)
def get_request(request_id: int, db: Session = Depends(get_db)):
    row = db.query(ServiceRequest).filter(ServiceRequest.id == request_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="request_not_found")
    return _to_request_out(row)


@app.put("/requests/{request_id}", response_model=RequestOut)
def update_request(
    request_id: int, payload: RequestUpdate, db: Session = Depends(get_db)
):
    row = db.query(ServiceRequest).filter(ServiceRequest.id == request_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="request_not_found")

    if row.status == "done" and payload.status in ("open", "in_progress"):
        raise HTTPException(status_code=400, detail="invalid_transition")

    row.status = payload.status
    if payload.category is not None:
        row.category = payload.category
    if payload.priority is not None:
        row.priority = payload.priority
    if payload.draft_reply is not None:
        row.draft_reply = payload.draft_reply

    db.commit()
    db.refresh(row)
    return _to_request_out(row)


@app.post("/triage", response_model=TriageOut)
def triage_message(payload: TriageIn):
    try:
        return run_triage(payload.message)
    except LLMError as exc:
        raise HTTPException(status_code=500, detail="llm_error") from exc
