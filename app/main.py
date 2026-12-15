from fastapi import FastAPI
from app.api.routes import router
from app.core.config import settings

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Agentic citizen assistance prototype. Demo scheme data is synthetic.",
)
app.include_router(router, prefix="/api/v1")

@app.get("/health", tags=["System"])
def health():
    return {"status": "ok", "service": settings.app_name, "environment": settings.environment}
