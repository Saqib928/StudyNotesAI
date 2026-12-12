"""Daily quota endpoint powering the real-time frontend progress bar."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    RequestIdentity,
    build_response,
    get_current_identity,
    get_quota_service,
)
from app.core.database import get_db
from app.schemas.common import ApiResponse, QuotaInfo
from app.services.quota_service import QuotaService

router = APIRouter(prefix="/quota", tags=["Quota"])


@router.get("", response_model=ApiResponse[QuotaInfo])
async def get_quota(
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    quota_service: QuotaService = Depends(get_quota_service),
) -> ApiResponse[QuotaInfo]:
    """Return remaining daily AI requests and UTC reset time without consuming quota."""
    quota = await quota_service.get_status(db, identity.profile.user_key)
    return build_response(request, quota, quota=quota)

