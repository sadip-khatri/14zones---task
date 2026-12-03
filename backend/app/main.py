import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestLoggingMiddleware, setup_logging
from app.db.session import engine

logger = logging.getLogger(__name__)

DESCRIPTION = """
Mini **Service Booking & Order Management** API.

* Customers browse services, book a time slot, view their history and cancel eligible bookings.
* Admins manage the catalogue and move bookings through their lifecycle.

**Try it:** `POST /api/v1/auth/login` (or click **Authorize**; put your email in *username*), then call any
protected endpoint. Errors always look like `{"error": {"code", "message", "details"}}`.
"""

TAGS = [
    {"name": "Authentication", "description": "Register, log in, current profile."},
    {"name": "Services", "description": "Public catalogue + admin management."},
    {"name": "Bookings", "description": "Customer bookings."},
    {"name": "Admin", "description": "Admin-only booking oversight and dashboard stats."},
    {"name": "Users", "description": "Admin-only user listing."},
    {"name": "System", "description": "Health check."},
]


def create_app() -> FastAPI:
    setup_logging()
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description=DESCRIPTION,
        openapi_tags=TAGS,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/health", tags=["System"], summary="Liveness + database check")
    def health():
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok"}

    logger.info("App started env=%s", settings.ENVIRONMENT)
    return app


app = create_app()
