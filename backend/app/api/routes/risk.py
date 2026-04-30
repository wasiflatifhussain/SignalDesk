from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.portfolio import get_demo_portfolio
from app.db.session import get_db
from app.schemas import RiskSnapshotRead
from app.services.risk_metrics import build_risk_snapshot

router = APIRouter(prefix="/api/portfolio", tags=["risk metrics"])


@router.get("/risk-snapshot", response_model=RiskSnapshotRead)
def read_risk_snapshot(db: Session = Depends(get_db)) -> dict:
    portfolio = get_demo_portfolio(db)
    return build_risk_snapshot(db, portfolio)
