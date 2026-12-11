from fastapi import APIRouter

from app.core.version import APP_VERSION

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health() -> dict[str, str]:
    """Liveness, plus the running version so a deploy can be confirmed from outside."""
    return {"status": "ok", "version": APP_VERSION}
