from fastapi import APIRouter

from app.api.routes.copilot import router as copilot_router
from app.api.routes.health import router as health_router
from app.api.routes.market import router as market_router
from app.api.routes.portfolio import router as portfolio_router
from app.api.routes.reports import router as reports_router
from app.api.routes.risk import router as risk_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(portfolio_router)
api_router.include_router(market_router)
api_router.include_router(risk_router)
api_router.include_router(reports_router)
api_router.include_router(copilot_router)
