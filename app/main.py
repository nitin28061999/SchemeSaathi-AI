from fastapi import FastAPI, HTTPException, status

from app.api.routes import router
from app.core.config import settings
from app.core.logging_config import configure_logging
from app.middleware.request_context import RequestContextMiddleware

configure_logging()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Agentic citizen assistance prototype. Demo scheme data is synthetic.",
)

app.add_middleware(RequestContextMiddleware)

app.include_router(router, prefix="/api/v1")


@app.get("/health", tags=["System"])
def health():
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.environment,
    }


@app.get("/health/live", tags=["System"])
def liveness():
    """Confirm that the API process is responding."""
    return {"status": "alive"}


@app.get("/health/ready", tags=["System"])
def readiness():
    """Confirm that the API and its SQLite database are ready."""
    from app.api.routes import case_store

    if not case_store.health_check():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable.",
        )

    return {"status": "ready", "database": "available"}
