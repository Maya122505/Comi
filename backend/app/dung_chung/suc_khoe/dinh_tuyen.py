from fastapi import APIRouter

from backend.app.schemas.health import HealthResponse

router = APIRouter(prefix="/api", tags=["Foundation"])


@router.get("/health", response_model=HealthResponse)
def health():
    """Liveness only. Does not claim database or business readiness."""
    return HealthResponse()
