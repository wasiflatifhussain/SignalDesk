from datetime import datetime, timezone

from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models import Portfolio, Report, ReportSource
from app.services.report_context_builder import build_report_context


def generate_report(db: Session, portfolio: Portfolio) -> Report:
    settings = get_settings()
    report = Report(
        portfolio_id=portfolio.id,
        status="running",
        market_data_provider=settings.market_data_provider,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    try:
        report_json, sources = build_report_context(db, portfolio)
        report.status = "completed"
        report.generated_at = datetime.now(timezone.utc)
        report.report_json = report_json
        for source in sources:
            db.add(ReportSource(report_id=report.id, **source))
    except Exception as exc:
        report.status = "failed"
        report.error_message = str(exc)
    db.commit()
    db.refresh(report)

    loaded = (
        db.query(Report)
        .options(selectinload(Report.sources))
        .filter(Report.id == report.id)
        .one()
    )
    return loaded
