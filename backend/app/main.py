"""VALORA AI API."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import get_settings
from app.db import SessionLocal, engine
from app.models import Base, User
from app.security import hash_password, user_by_email

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("valora")


def _prepare_database() -> None:
    settings = get_settings()
    if settings.env == "production" and settings.jwt_secret == "dev-only-change-me":
        raise RuntimeError("Set JWT_SECRET before running VALORA in production.")
    Base.metadata.create_all(engine)
    session = SessionLocal()
    try:
        email = "demo@valora.ai"
        if user_by_email(session, email) is None:
            session.add(User(email=email, name="Demo Analyst", password_hash=hash_password("ValoraDemo#1")))
            session.commit()
            logger.info("Seeded local demo account demo@valora.ai")
    finally:
        session.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    _prepare_database()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="VALORA AI", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    app.include_router(router)
    return app


app = create_app()
