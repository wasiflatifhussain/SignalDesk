from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import get_db
from app.models import Portfolio, Report, User
from app.schemas import ReportListItemRead, ReportRead, ReportRunRead
from app.services.portfolio_context import get_current_user_portfolio
from app.services.report_generator import generate_report
from app.services.usage_limiter import (
    UsageAction,
    UsageLimitExceeded,
    ensure_usage_allowed,
    record_usage_event,
    usage_limit_error_detail,
)

router = APIRouter(prefix="/api/reports", tags=["reports"])
logger = get_logger(__name__)


def _report_list_item(report: Report, portfolio: Portfolio) -> dict:
    report_json = report.report_json or {}
    portfolio_json = report_json.get("portfolio") if isinstance(report_json, dict) else {}
    risk_json = report_json.get("risk") if isinstance(report_json, dict) else {}
    news_impacts = report_json.get("news_impacts") if isinstance(report_json, dict) else []
    summary = portfolio_json.get("summary") if isinstance(portfolio_json, dict) else {}

    return {
        "id": report.id,
        "portfolio_id": report.portfolio_id,
        "portfolio_name": portfolio.name,
        "status": report.status,
        "generated_at": report.generated_at,
        "created_at": report.created_at,
        "updated_at": report.updated_at,
        "market_data_provider": report.market_data_provider,
        "ai_provider": report.ai_provider,
        "ai_model": report.ai_model,
        "overall_risk_label": risk_json.get("overall_label") if isinstance(risk_json, dict) else None,
        "portfolio_value": (
            float(summary["total_value"])
            if isinstance(summary, dict) and summary.get("total_value") is not None
            else None
        ),
        "news_count": len(news_impacts) if isinstance(news_impacts, list) else 0,
        "error_message": report.error_message,
    }


def _get_owned_report(db: Session, report_id: int, user: User) -> Report:
    report = db.scalar(
        select(Report)
        .join(Portfolio, Report.portfolio_id == Portfolio.id)
        .options(selectinload(Report.sources))
        .where(Report.id == report_id, Portfolio.user_id == user.id)
    )
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return report


@router.post("/run", response_model=ReportRunRead, status_code=status.HTTP_201_CREATED)
def run_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    portfolio = get_current_user_portfolio(db, current_user)
    if not portfolio.holdings:
        logger.warning("Report run rejected user_id=%s reason=no_holdings", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add at least one holding before running a report.",
        )
    try:
        ensure_usage_allowed(db, user_id=current_user.id, action_type=UsageAction.REPORT_RUN)
    except UsageLimitExceeded as exc:
        logger.info(
            "Report run rejected user_id=%s reason=usage_limit scope=%s used=%s limit=%s",
            current_user.id,
            exc.status.scope,
            exc.status.used,
            exc.status.limit,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=usage_limit_error_detail(exc.status),
        ) from exc

    report = generate_report(db, portfolio)
    record_usage_event(
        db,
        user_id=current_user.id,
        action_type=UsageAction.REPORT_RUN,
        resource_type="report",
        resource_id=report.id,
        provider=report.ai_provider,
        model=report.ai_model,
        metadata={"status": report.status},
    )
    db.commit()
    logger.info("Report run response user_id=%s report_id=%s status=%s", current_user.id, report.id, report.status)
    return {"report_id": report.id, "status": report.status}


@router.get("", response_model=list[ReportListItemRead])
def list_reports(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    settings = get_settings()
    rows = db.execute(
        select(Report, Portfolio)
        .join(Portfolio, Report.portfolio_id == Portfolio.id)
        .where(Portfolio.user_id == current_user.id)
        .order_by(Report.created_at.desc(), Report.id.desc())
        .limit(settings.reports_list_limit)
    ).all()
    logger.info("Reports listed user_id=%s count=%s", current_user.id, len(rows))
    return [_report_list_item(report, portfolio) for report, portfolio in rows]


@router.get("/{report_id}", response_model=ReportRead)
def read_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Report:
    return _get_owned_report(db, report_id, current_user)
