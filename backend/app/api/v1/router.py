"""Aggregates all version 1 routers under /api/v1."""

from fastapi import APIRouter

from app.api.v1 import auth, backup, chat, flashcards, health, notes, quota, sources

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(quota.router)
api_v1_router.include_router(sources.router)
api_v1_router.include_router(notes.router)
api_v1_router.include_router(chat.router)
api_v1_router.include_router(flashcards.router)
api_v1_router.include_router(backup.router)
