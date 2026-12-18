from fastapi import FastAPI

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
