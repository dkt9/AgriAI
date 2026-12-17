from fastapi import APIRouter

from app.api.routers import chat, conversations, documents, feedback, health


api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(documents.router)
api_router.include_router(chat.router)
api_router.include_router(conversations.router)
api_router.include_router(feedback.router)
