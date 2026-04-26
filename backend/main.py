import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing_extensions import TypedDict

from backend.config import get_settings
from backend.integrations.woocommerce import woocommerce_client
from backend.routes.agent_routes import router as agent_router
from backend.routes.chat_routes import router as chat_router
from backend.routes.crm_routes import router as crm_router
from backend.routes.pim_routes import router as pim_router
from backend.routes.search_routes import router as search_router
from backend.services.ai_service import ai_service
from backend.services.crm_service import crm_service
from backend.services.embedding_service import embedding_service
from backend.services.pim_service import pim_service
from database.db import DatabaseStatus, get_database

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

RuntimeMode = Literal["unavailable", "demo", "live", "degraded", "local"]


class WooCommerceHealth(TypedDict):
    configured: bool
    mode: Literal["live", "mock", "disabled"]


class IntegrationsHealth(TypedDict):
    woocommerce: WooCommerceHealth


class HealthPayload(TypedDict):
    status: Literal["ok"]
    app: str
    version: str
    environment: str
    api_prefix: str
    ai_provider: str
    embedding_backend: str
    demo_mode: bool
    runtime_mode: RuntimeMode
    database: DatabaseStatus
    integrations: IntegrationsHealth
    production_ready: bool


class ReadinessPayload(HealthPayload):
    ready: bool


class RootPayload(TypedDict):
    message: str
    docs: str
    health: str
    readiness: str


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    database = get_database()
    embedding_backend = embedding_service.backend_name

    if settings.demo_mode:
        crm_service.seed_demo_data()
        pim_service.seed_demo_products()

    logger.info(
        "Application started with db=%s, ai=%s, embeddings=%s, demo_mode=%s",
        database.status()["backend"],
        ai_service.provider_name,
        embedding_backend,
        settings.demo_mode,
    )
    yield
    database.close()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(crm_router, prefix=settings.api_prefix)
app.include_router(pim_router, prefix=settings.api_prefix)
app.include_router(chat_router, prefix=settings.api_prefix)
app.include_router(search_router, prefix=settings.api_prefix)
app.include_router(agent_router, prefix=settings.api_prefix)


@app.middleware("http")
async def request_logging_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    request_id = str(uuid4())[:8]
    started_at = perf_counter()
    request.state.request_id = request_id

    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled error for %s %s", request.method, request.url.path)
        response = JSONResponse(
            status_code=500,
            content={
                "detail": "Internal server error",
                "request_id": request_id,
                "path": request.url.path,
            },
        )

    duration_ms = round((perf_counter() - started_at) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    logger.info("%s %s -> %s in %sms", request.method, request.url.path, response.status_code, duration_ms)
    return response


def build_health_payload() -> HealthPayload:
    database = get_database()
    database_status = database.status()
    runtime_mode: RuntimeMode
    if not database_status["connected"]:
        runtime_mode = "unavailable"
    elif settings.demo_mode:
        runtime_mode = "demo"
    elif database_status["backend"] == "mongodb":
        runtime_mode = "live"
    elif database_status["fallback_active"]:
        runtime_mode = "degraded"
    else:
        runtime_mode = "local"

    using_real_integrations = runtime_mode == "live"

    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "api_prefix": settings.api_prefix,
        "ai_provider": ai_service.provider_name,
        "embedding_backend": embedding_service.backend_name,
        "demo_mode": settings.demo_mode,
        "runtime_mode": runtime_mode,
        "database": database_status,
        "integrations": {
            "woocommerce": {
                "configured": woocommerce_client.configured,
                "mode": "live" if woocommerce_client.configured else ("mock" if settings.demo_mode else "disabled"),
            }
        },
        "production_ready": using_real_integrations,
    }


@app.get("/")
def root() -> RootPayload:
    return {
        "message": settings.app_name,
        "docs": "/docs",
        "health": f"{settings.api_prefix}/health",
        "readiness": f"{settings.api_prefix}/health/ready",
    }


@app.get(f"{settings.api_prefix}/health")
def health() -> HealthPayload:
    return build_health_payload()


@app.get(f"{settings.api_prefix}/health/ready")
def readiness() -> JSONResponse:
    payload = build_health_payload()
    database_connected = payload["database"]["connected"]
    status_code = 200 if database_connected else 503
    readiness_payload: ReadinessPayload = {
        **payload,
        "ready": database_connected,
    }
    return JSONResponse(status_code=status_code, content=readiness_payload)
