from fastapi import APIRouter

router = APIRouter()

from .endpoints import chat, documents, workflows, health

router.include_router(chat.router, prefix="/chat", tags=["chat"])
router.include_router(documents.router, prefix="/documents", tags=["documents"])
router.include_router(workflows.router, prefix="/workflows", tags=["workflows"])
router.include_router(health.router, prefix="/health", tags=["health"])