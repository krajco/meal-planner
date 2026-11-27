from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import settings_dep
from app.core.config import Settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health(settings: Annotated[Settings, Depends(settings_dep)]) -> dict[str, str]:
    return {"status": "ok", "app_env": settings.app_env}
