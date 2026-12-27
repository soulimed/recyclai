"""RECYCLAI FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.middleware import CorrelationIdMiddleware
from app.core.security import resolve_jwt_secret

settings = get_settings()
logger = logging.getLogger("recyclai.startup")


def _startup_validation() -> None:
    """Fail fast on unsafe shared-deployment configuration."""
    env = settings.environment.lower()
    # Resolve JWT (raises outside development when secret missing)
    secret = resolve_jwt_secret()
    if env not in {"development", "test", "local"} and secret.startswith("recyclai-dev-only"):
        raise RuntimeError("Refusing to start: JWT_SECRET must be set for non-development environments")
    if not settings.upload_dir:
        raise RuntimeError("UPLOAD_DIR must be configured")
    logger.info(
        "startup ok app=%s version=%s environment=%s upload_dir=%s",
        settings.app_name,
        __version__,
        settings.environment,
        settings.upload_dir,
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    _startup_validation()
    yield


app = FastAPI(
    title=settings.app_name,
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(CorrelationIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": __version__,
        "environment": settings.environment,
    }


@app.get("/ready", tags=["health"])
def ready() -> dict[str, str]:
    from app.api.v1.health import api_ready

    return api_ready()
