"""
AI JobPilot — FastAPI Application Entry Point
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import settings

# Configure structured logging
logging.basicConfig(level=logging.DEBUG if settings.DEBUG else logging.INFO)
logger = logging.getLogger("jobpilot")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("AI JobPilot starting up...")
    # Initialize DB (create tables in SQLite dev mode)
    if settings.DB_TYPE == "sqlite":
        from app.core.database import create_all_tables
        await create_all_tables()
        logger.info("SQLite tables initialized")
    # Seed job sources
    try:
        from app.scripts.seed import seed_job_sources
        await seed_job_sources()
    except Exception as e:
        logger.warning(f"Seed failed (non-fatal): {e}")
    yield
    logger.info("AI JobPilot shutting down...")


# Rate limiter
limiter = Limiter(key_func=get_remote_address, default_limits=[settings.RATE_LIMIT_DEFAULT])

app = FastAPI(
    title="AI JobPilot API",
    description="Private AI-powered job discovery and application management platform",
    version="0.1.0",
    docs_url="/api/docs" if not settings.is_production else None,
    redoc_url="/api/redoc" if not settings.is_production else None,
    lifespan=lifespan,
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.APP_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global error handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled error: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal error occurred. Please try again."},
    )


# Health check
@app.get("/health", tags=["System"])
async def health_check():
    return {"status": "healthy", "app": settings.APP_NAME, "version": "0.1.0"}


# Register routers
from app.api.v1.routers import (
    analytics,
    applications,
    assistant,
    auth,
    automation,
    documents,
    integrations,
    interviews,
    jobs,
    matches,
    notifications,
    profile,
    users,
)

API_PREFIX = "/api/v1"

app.include_router(auth.router, prefix=API_PREFIX + "/auth", tags=["Authentication"])
app.include_router(users.router, prefix=API_PREFIX + "/users", tags=["Users"])
app.include_router(profile.router, prefix=API_PREFIX + "/profile", tags=["Profile"])
app.include_router(jobs.router, prefix=API_PREFIX + "/jobs", tags=["Jobs"])
app.include_router(matches.router, prefix=API_PREFIX + "/matches", tags=["Matches"])
app.include_router(applications.router, prefix=API_PREFIX + "/applications", tags=["Applications"])
app.include_router(automation.router, prefix=API_PREFIX + "/automation", tags=["Automation"])
app.include_router(documents.router, prefix=API_PREFIX + "/documents", tags=["Documents"])
app.include_router(interviews.router, prefix=API_PREFIX + "/interviews", tags=["Interviews"])
app.include_router(notifications.router, prefix=API_PREFIX + "/notifications", tags=["Notifications"])
app.include_router(analytics.router, prefix=API_PREFIX + "/analytics", tags=["Analytics"])
app.include_router(assistant.router, prefix=API_PREFIX + "/assistant", tags=["AI Assistant"])
app.include_router(integrations.router, prefix=API_PREFIX + "/integrations", tags=["Integrations"])
