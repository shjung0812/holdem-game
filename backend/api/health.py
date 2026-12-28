from fastapi import APIRouter

router = APIRouter(tags=["system"])


@router.get("/api/health")
def health() -> dict[str, str]:
    """Report that the FastAPI process is responding."""
    return {"status": "ok"}
