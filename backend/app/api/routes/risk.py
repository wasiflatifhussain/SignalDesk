from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.logging import get_logger
from app.db.session import get_db
from app.models import User
from app.schemas import RiskSnapshotRead
from app.services.portfolio_context import get_current_user_portfolio
from app.services.risk_metrics import build_risk_snapshot

router = APIRouter(prefix="/api/portfolio", tags=["risk metrics"])
logger = get_logger(__name__)


@router.get("/risk-snapshot", response_model=RiskSnapshotRead)
def read_risk_snapshot(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    portfolio = get_current_user_portfolio(db, current_user)
    snapshot = build_risk_snapshot(db, portfolio)
    logger.info(
        "Risk snapshot served user_id=%s portfolio_id=%s overall_label=%s warnings=%s",
        current_user.id,
        portfolio.id,
        snapshot["overall_label"],
        len(snapshot["data_warnings"]),
    )
    return snapshot
