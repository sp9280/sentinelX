import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core import models_registry  # noqa: F401
from app.core.config import get_settings
from app.core.exceptions import (
    SentinelXError,
    http_exception_handler,
    sentinelx_exception_handler,
    validation_exception_handler,
)
from app.core.middleware import (
    BodySizeLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.redis_client import close_redis, get_redis
from app.core.session import dispose_engine, get_engine
from app.modules.access.router import router as access_router
from app.modules.analytics.router import router as analytics_router
from app.modules.assets.router import router as assets_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.behavior.router import router as behavior_router
from app.modules.detection.router import router as detection_router
from app.modules.events.router import router as events_router
from app.modules.incidents.router import router as incidents_router
from app.modules.intelligence.router import router as intelligence_router
from app.modules.notifications.router import router as notifications_router
from app.modules.organizations.router import router as organizations_router
from app.modules.users.router import router as users_router
from app.modules.ws.router import router as ws_router

settings = get_settings()
logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await close_redis()
    await dispose_engine()


def create_app() -> FastAPI:
    app = FastAPI(
        title="SentinelX API",
        version="0.1.0",
        description="Defensive Cybersecurity Monitoring and Threat Intelligence Platform",
        lifespan=lifespan,
    )

    # Middleware (outermost runs first)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(RequestContextMiddleware)

    # Exception handlers
    app.add_exception_handler(SentinelXError, sentinelx_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)

    # Health & Readiness & Metrics
    @app.get("/health", tags=["Health"])
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "sentinelx"}

    @app.get("/ready", tags=["Health"])
    async def ready() -> dict[str, str]:
        engine = get_engine()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        redis_client = await get_redis()
        redis_status = "ok" if redis_client is not None else "unavailable"
        return {"status": "ready", "database": "ok", "redis": redis_status}

    @app.get("/metrics", tags=["Observability"])
    async def metrics() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    # Versioned API v1 routers
    prefix = settings.api_v1_prefix
    app.include_router(auth_router, prefix=prefix)
    app.include_router(organizations_router, prefix=prefix)
    app.include_router(users_router, prefix=prefix)
    app.include_router(access_router, prefix=prefix)
    app.include_router(assets_router, prefix=prefix)
    app.include_router(events_router, prefix=prefix)
    app.include_router(detection_router, prefix=prefix)
    app.include_router(incidents_router, prefix=prefix)
    app.include_router(intelligence_router, prefix=prefix)
    app.include_router(behavior_router, prefix=prefix)
    app.include_router(notifications_router, prefix=prefix)
    app.include_router(audit_router, prefix=prefix)
    app.include_router(analytics_router, prefix=prefix)

    # WebSocket routes
    app.include_router(ws_router)

    return app


app = create_app()
