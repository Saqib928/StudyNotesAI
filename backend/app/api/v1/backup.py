"""1-click workspace JSON export/import endpoints."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RequestIdentity, build_response, get_current_identity
from app.core.database import get_db
from app.schemas.backup import WorkspaceBackupBundle
from app.schemas.common import ApiResponse
from app.services.backup_service import BackupService

router = APIRouter(prefix="/backup", tags=["Backup"])


@router.get("/export", response_model=ApiResponse[WorkspaceBackupBundle])
async def export_backup(
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse[WorkspaceBackupBundle]:
    """Export all user sources, notes, and SM-2 flashcards as portable JSON."""
    bundle = await BackupService().export_workspace(db, identity.profile.user_key)
    return build_response(request, bundle)


@router.post("/import", response_model=ApiResponse[dict[str, int]])
async def import_backup(
    bundle: WorkspaceBackupBundle,
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, int]]:
    """Restore a previously exported workspace JSON bundle."""
    result = await BackupService().import_workspace(db, user_key=identity.profile.user_key, bundle=bundle)
    return build_response(request, result)
