from fastapi import APIRouter


from app.api.v1.routers.auth import router as auth_router
from app.api.v1.routers.credit_notes import router as credit_notes_router
from app.api.v1.routers.customers import router as customers_router
from app.api.v1.routers.invoices import router as invoices_router
from app.api.v1.routers.products import router as products_router
from app.api.v1.routers.stock import router as stock_router


api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(credit_notes_router)
api_router.include_router(customers_router)
api_router.include_router(invoices_router)
api_router.include_router(products_router)
api_router.include_router(stock_router)
