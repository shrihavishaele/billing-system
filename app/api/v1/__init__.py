from fastapi import APIRouter

from app.api.v1.routers import api_router as routers_api_router


api_router = APIRouter(prefix="/api/v1")
api_router.include_router(routers_api_router)
