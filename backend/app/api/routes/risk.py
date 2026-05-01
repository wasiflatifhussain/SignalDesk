from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas import RiskSnapshotRead
from app.services.portfolio_context import get_current_user_portfolio
from app.services.risk_metrics import build_risk_snapshot

router = APIRouter(prefix="/api/portfolio", tags=["risk metrics"])


@router.get("/risk-snapshot", response_model=RiskSnapshotRead)
def read_risk_snapshot(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    portfolio = get_current_user_portfolio(db, current_user)
    return build_risk_snapshot(db, portfolio)
