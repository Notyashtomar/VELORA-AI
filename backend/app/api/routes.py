"""HTTP API for retrieval, valuation, saved studies and exports."""

from __future__ import annotations

import re
import secrets
import time
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.analyst import build_research, with_language_model
from app.config import get_settings
from app.db import get_db
from app.engine.formulas import FORMULAS
from app.exports import build_csv_zip
from app.exports.excel import build_workbook
from app.exports.pdf import build_pdf
from app.models import AuditEvent, ModelVersion, Project, User
from app.security import create_access_token, hash_key, hash_password, optional_user, user_by_email, verify_password
from app.services.analysis import run_analysis

router = APIRouter(prefix="/api")
TICKER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.\-]{0,19}$")
_HITS: dict[str, list[float]] = defaultdict(list)


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str | None = None


class AnalysisRequest(BaseModel):
    assumptions: dict | None = None
    include_comps: bool = False
    peers: list[str] | None = None
    period_type: str = "annual"
    display_currency: str | None = None
    refresh: bool = False
    unit: str = "auto"


class ProjectCreate(BaseModel):
    ticker: str
    name: str | None = None
    assumptions: dict | None = None


class ProjectUpdate(BaseModel):
    name: str | None = None
    assumptions: dict | None = None


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    assumptions: dict | None = None
    period_type: str = "annual"
    display_currency: str | None = None


def _limit(key: str, limit: int, window: int = 60) -> None:
    now = time.time()
    _HITS[key] = [stamp for stamp in _HITS[key] if now - stamp < window]
    if len(_HITS[key]) >= limit:
        raise HTTPException(status_code=429, detail="Too many requests. Wait a minute and try again.")
    _HITS[key].append(now)


def _ticker(value: str) -> str:
    ticker = value.strip().upper()
    if not TICKER_RE.match(ticker):
        raise HTTPException(status_code=422, detail="Ticker format is not valid.")
    return ticker


def _client_key(forwarded: str | None) -> str:
    return (forwarded or "local").split(",")[0].strip()


def _audit(db: Session, action: str, project_id: str | None, user_id: str | None, detail: dict) -> None:
    db.add(AuditEvent(project_id=project_id, user_id=user_id, action=action, detail_json=detail, created_at=datetime.now(timezone.utc)))


def _summary(analysis: dict) -> dict:
    dcf = analysis.get("dcf") or {}
    forecast = (analysis.get("model") or {}).get("forecast") or []
    return {
        "generated_at": analysis.get("generated_at"),
        "implied_share_price": dcf.get("implied_share_price"),
        "equity_value": dcf.get("equity_value"),
        "enterprise_value": dcf.get("enterprise_value"),
        "upside": dcf.get("upside"),
        "wacc": (analysis.get("wacc") or {}).get("wacc"),
        "final_revenue": forecast[-1].get("revenue") if forecast else None,
        "final_net_income": forecast[-1].get("net_income") if forecast else None,
        "model_status": (analysis.get("model") or {}).get("status"),
        "dcf_status": dcf.get("status"),
    }


def _project_or_404(db: Session, project_id: str, user: User | None, project_key: str | None) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Saved study not found.")
    if user is not None and project.user_id == user.id:
        return project
    if project_key and project.access_key_hash and hash_key(project_key) == project.access_key_hash:
        return project
    raise HTTPException(status_code=403, detail="You do not have access to this study.")


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "valora-api"}


@router.get("/system")
def system() -> dict:
    settings = get_settings()
    return {
        "environment": settings.env,
        "database": "sqlite" if settings.database_url.startswith("sqlite") else "postgresql",
        "data_provider_setting": settings.data_provider,
        "credentials": {
            "fmp": bool(settings.fmp_api_key),
            "alphavantage": bool(settings.alphavantage_api_key),
            "openai": bool(settings.openai_api_key),
            "sec_user_agent": bool(settings.sec_user_agent.strip()),
        },
        "statement_basis": "consolidated",
        "standalone_statements": False,
        "standalone_reason": "No connected provider supplies Indian standalone statutory statements in this build.",
        "disclaimer": "VALORA AI is an analytical tool. It is not investment advice.",
    }


@router.get("/formulas")
def formulas() -> dict:
    return {"formulas": FORMULAS}


@router.post("/auth/register")
def register(body: Credentials, db: Session = Depends(get_db), x_forwarded_for: str | None = Header(default=None)) -> dict:
    _limit(f"register:{_client_key(x_forwarded_for)}", 10)
    email = body.email.lower()
    if user_by_email(db, email):
        raise HTTPException(status_code=409, detail="An account with that email already exists.")
    user = User(email=email, name=(body.name or email.split("@")[0])[:255], password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"token": create_access_token(user.id, user.email), "user": {"id": user.id, "email": user.email, "name": user.name}}


@router.post("/auth/login")
def login(body: Credentials, db: Session = Depends(get_db), x_forwarded_for: str | None = Header(default=None)) -> dict:
    _limit(f"login:{_client_key(x_forwarded_for)}", 15)
    user = user_by_email(db, body.email.lower())
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    return {"token": create_access_token(user.id, user.email), "user": {"id": user.id, "email": user.email, "name": user.name}}


@router.get("/auth/me")
def me(user: User | None = Depends(optional_user)) -> dict:
    if user is None:
        return {"user": None}
    return {"user": {"id": user.id, "email": user.email, "name": user.name}}


@router.get("/companies/universe")
def universe() -> dict:
    from app.data.universe import UNIVERSE

    return {"companies": UNIVERSE}


@router.get("/companies/search")
def search(q: str = "", x_forwarded_for: str | None = Header(default=None), db: Session = Depends(get_db)) -> dict:
    _limit(f"search:{_client_key(x_forwarded_for)}", 60)
    from app.services.market import MarketDataService

    hits = MarketDataService(get_settings(), db).search(q)
    return {"results": hits}


@router.post("/analysis/{ticker}")
def analysis(ticker: str, body: AnalysisRequest | None = None, x_forwarded_for: str | None = Header(default=None), db: Session = Depends(get_db)) -> dict:
    _limit(f"analysis:{_client_key(x_forwarded_for)}", 30)
    symbol = _ticker(ticker)
    payload = body or AnalysisRequest()
    try:
        result = run_analysis(
            symbol,
            get_settings(),
            db,
            assumptions_override=payload.assumptions,
            include_comps=payload.include_comps,
            peers=payload.peers,
            period_type=payload.period_type,
            display_currency=payload.display_currency,
            refresh=payload.refresh,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"The data request failed: {exc}") from exc
    if result.get("status") == "unavailable":
        raise HTTPException(status_code=404, detail=result.get("reason") or "Financial data is unavailable.")
    return result


@router.post("/analysis/{ticker}/ask")
def ask(ticker: str, body: Question, x_forwarded_for: str | None = Header(default=None), db: Session = Depends(get_db)) -> dict:
    _limit(f"ask:{_client_key(x_forwarded_for)}", 12)
    result = run_analysis(
        _ticker(ticker),
        get_settings(),
        db,
        assumptions_override=body.assumptions,
        period_type=body.period_type,
        display_currency=body.display_currency,
    )
    if result.get("status") == "unavailable":
        raise HTTPException(status_code=404, detail=result.get("reason") or "Financial data is unavailable.")
    draft = build_research(result, body.question.strip())
    return with_language_model(draft, get_settings())


@router.post("/analysis/{ticker}/export/{fmt}")
def export_analysis(ticker: str, fmt: str, body: AnalysisRequest | None = None, db: Session = Depends(get_db)) -> Response:
    if fmt not in {"xlsx", "pdf", "csv"}:
        raise HTTPException(status_code=404, detail="Export format must be xlsx, pdf or csv.")
    payload = body or AnalysisRequest()
    result = run_analysis(
        _ticker(ticker),
        get_settings(),
        db,
        assumptions_override=payload.assumptions,
        include_comps=payload.include_comps,
        peers=payload.peers,
        period_type="annual",
        display_currency=payload.display_currency,
        refresh=payload.refresh,
    )
    if result.get("status") == "unavailable":
        raise HTTPException(status_code=404, detail=result.get("reason") or "Financial data is unavailable.")
    return _file(result, fmt, payload.unit)


@router.get("/projects")
def list_projects(user: User | None = Depends(optional_user), db: Session = Depends(get_db)) -> dict:
    if user is None:
        return {"projects": []}
    rows = db.scalars(select(Project).where(Project.user_id == user.id).order_by(Project.updated_at.desc())).all()
    return {"projects": [_project_json(row) for row in rows]}


@router.post("/projects")
def create_project(
    body: ProjectCreate,
    user: User | None = Depends(optional_user),
    db: Session = Depends(get_db),
) -> dict:
    symbol = _ticker(body.ticker)
    raw_key = secrets.token_urlsafe(24)
    project = Project(
        user_id=user.id if user else None,
        access_key_hash=hash_key(raw_key),
        name=(body.name or f"{symbol} study")[:255],
        ticker=symbol,
        assumptions_json=body.assumptions,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(project)
    db.flush()
    _audit(db, "study_created", project.id, user.id if user else None, {"ticker": symbol})
    if body.assumptions:
        db.add(ModelVersion(project_id=project.id, label="Initial assumptions", assumptions_json=body.assumptions, summary_json=None))
    db.commit()
    db.refresh(project)
    return {"project": _project_json(project), "access_key": raw_key}


@router.get("/projects/{project_id}")
def get_project(project_id: str, x_project_key: str | None = Header(default=None), user: User | None = Depends(optional_user), db: Session = Depends(get_db)) -> dict:
    project = _project_or_404(db, project_id, user, x_project_key)
    return {"project": _project_json(project)}


@router.put("/projects/{project_id}")
def update_project(
    project_id: str,
    body: ProjectUpdate,
    x_project_key: str | None = Header(default=None),
    user: User | None = Depends(optional_user),
    db: Session = Depends(get_db),
) -> dict:
    project = _project_or_404(db, project_id, user, x_project_key)
    if body.name:
        project.name = body.name[:255]
    if body.assumptions is not None:
        project.assumptions_json = body.assumptions
        db.add(ModelVersion(project_id=project.id, label="Assumptions updated", assumptions_json=body.assumptions, summary_json=None, created_at=datetime.now(timezone.utc)))
        _audit(db, "assumptions_updated", project.id, user.id if user else None, {"keys": list(body.assumptions.keys())[:40]})
    project.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(project)
    return {"project": _project_json(project)}


@router.post("/projects/{project_id}/run")
def run_project(project_id: str, x_project_key: str | None = Header(default=None), user: User | None = Depends(optional_user), db: Session = Depends(get_db)) -> dict:
    project = _project_or_404(db, project_id, user, x_project_key)
    result = run_analysis(project.ticker, get_settings(), db, assumptions_override=project.assumptions_json)
    if result.get("status") == "unavailable":
        raise HTTPException(status_code=404, detail=result.get("reason") or "Financial data is unavailable.")
    summary = _summary(result)
    db.add(ModelVersion(project_id=project.id, label="Analysis run", assumptions_json=project.assumptions_json, summary_json=summary, created_at=datetime.now(timezone.utc)))
    _audit(db, "analysis_run", project.id, user.id if user else None, summary)
    project.updated_at = datetime.now(timezone.utc)
    db.commit()
    return result


@router.get("/projects/{project_id}/versions")
def versions(project_id: str, x_project_key: str | None = Header(default=None), user: User | None = Depends(optional_user), db: Session = Depends(get_db)) -> dict:
    project = _project_or_404(db, project_id, user, x_project_key)
    rows = db.scalars(select(ModelVersion).where(ModelVersion.project_id == project.id).order_by(ModelVersion.created_at.desc())).all()
    return {
        "versions": [
            {"id": row.id, "label": row.label, "created_at": row.created_at.isoformat(), "summary": row.summary_json}
            for row in rows
        ]
    }


@router.get("/projects/{project_id}/versions/compare")
def compare(project_id: str, left: str, right: str, x_project_key: str | None = Header(default=None), user: User | None = Depends(optional_user), db: Session = Depends(get_db)) -> dict:
    project = _project_or_404(db, project_id, user, x_project_key)
    first = db.get(ModelVersion, left)
    second = db.get(ModelVersion, right)
    if first is None or second is None or first.project_id != project.id or second.project_id != project.id:
        raise HTTPException(status_code=404, detail="One of the versions was not found on this study.")
    return {"left": {"id": first.id, "label": first.label, "summary": first.summary_json}, "right": {"id": second.id, "label": second.label, "summary": second.summary_json}}


@router.get("/projects/{project_id}/audit")
def audit(project_id: str, x_project_key: str | None = Header(default=None), user: User | None = Depends(optional_user), db: Session = Depends(get_db)) -> dict:
    project = _project_or_404(db, project_id, user, x_project_key)
    rows = db.scalars(select(AuditEvent).where(AuditEvent.project_id == project.id).order_by(AuditEvent.created_at.desc())).all()
    return {"events": [{"id": row.id, "action": row.action, "created_at": row.created_at.isoformat(), "detail": row.detail_json} for row in rows]}


@router.post("/projects/{project_id}/export/{fmt}")
def export_project(project_id: str, fmt: str, unit: str = "auto", x_project_key: str | None = Header(default=None), user: User | None = Depends(optional_user), db: Session = Depends(get_db)) -> Response:
    project = _project_or_404(db, project_id, user, x_project_key)
    result = run_analysis(project.ticker, get_settings(), db, assumptions_override=project.assumptions_json, include_comps=False)
    if result.get("status") == "unavailable":
        raise HTTPException(status_code=404, detail=result.get("reason") or "Financial data is unavailable.")
    _audit(db, "exported", project.id, user.id if user else None, {"format": fmt})
    db.commit()
    return _file(result, fmt, unit)


def _file(analysis: dict, fmt: str, unit: str) -> Response:
    ticker = analysis.get("ticker") or "valora"
    if fmt == "xlsx":
        content = build_workbook(analysis, unit)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        name = f"valora-{ticker}.xlsx"
    elif fmt == "pdf":
        content = build_pdf(analysis)
        media = "application/pdf"
        name = f"valora-{ticker}.pdf"
    elif fmt == "csv":
        content = build_csv_zip(analysis)
        media = "application/zip"
        name = f"valora-{ticker}.zip"
    else:
        raise HTTPException(status_code=404, detail="Export format must be xlsx, pdf or csv.")
    return Response(content=content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _project_json(project: Project) -> dict:
    return {
        "id": project.id,
        "name": project.name,
        "ticker": project.ticker,
        "assumptions": project.assumptions_json,
        "created_at": project.created_at.isoformat() if project.created_at else None,
        "updated_at": project.updated_at.isoformat() if project.updated_at else None,
    }
