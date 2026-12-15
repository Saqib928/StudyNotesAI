"""1-click workspace JSON export/import endpoints."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.vector_store import VectorStorePort
from app.api.dependencies import (
    RequestIdentity,
    build_response,
    get_current_identity,
    get_gemini_client,
    get_vector_store,
)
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
    gemini: GeminiClient = Depends(get_gemini_client),
    vector_store: VectorStorePort = Depends(get_vector_store),
) -> ApiResponse[dict[str, int]]:
    """Restore a workspace JSON bundle and rebuild searchable chunks."""
    result = await BackupService(gemini=gemini, vector_store=vector_store).import_workspace(
        db,
        user_key=identity.profile.user_key,
        bundle=bundle,
    )
    return build_response(request, result)
