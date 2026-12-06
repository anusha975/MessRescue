from fastapi import APIRouter

from app.api.v1.endpoints import analytics, assistant, auth, batches, fees, menus, orders, predictions, rbac_scoped, retention, swiggy_mcp

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(rbac_scoped.router)
api_router.include_router(menus.router)
api_router.include_router(predictions.router)
api_router.include_router(batches.router)
api_router.include_router(fees.router)
api_router.include_router(assistant.router)
api_router.include_router(orders.router)
api_router.include_router(retention.router)
api_router.include_router(analytics.router)
api_router.include_router(swiggy_mcp.router)
