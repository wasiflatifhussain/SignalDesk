from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.logging import get_logger
from app.db.session import get_db
from app.models import User
from app.schemas import PortfolioRead
from app.services import market_data
from app.services.portfolio_context import get_current_user_portfolio, portfolio_with_market_context
from app.services.providers import ProviderError

router = APIRouter(prefix="/api/market", tags=["market data"])
logger = get_logger(__name__)


def _short_error(exc: ProviderError) -> str:
    labels = {
        "rate_limited": "data will update later",
        "missing_api_key": "not configured",
        "premium_required": "needs higher plan",
        "profile_unavailable": "details are unavailable",
        "quote_unavailable": "price is unavailable",
        "history_unavailable": "history is unavailable",
        "provider_unavailable": "provider is temporarily unavailable",
    }
    return labels.get(exc.code, str(exc))


def _refresh_message(errors: list[str]) -> str:
    if not errors:
        return "Market data refreshed."
    shown = ", ".join(errors[:4])
    if len(errors) > 4:
        shown += f", +{len(errors) - 4} more"
    return f"Portfolio data was partially updated. Pending items: {shown}."


@router.post("/refresh", response_model=PortfolioRead)
def refresh_market_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    portfolio = get_current_user_portfolio(db, current_user)
    if not portfolio.holdings:
        logger.info("Market refresh skipped user_id=%s reason=no_holdings", current_user.id)
        return portfolio_with_market_context(db, portfolio, "No holdings to refresh.")

    errors = []
    logger.info("Market refresh started user_id=%s holdings=%s", current_user.id, len(portfolio.holdings))
    for holding in portfolio.holdings:
        try:
            _, warning = market_data.get_quote_with_stale_fallback(db, holding.ticker)
            if warning:
                errors.append(f"{holding.ticker} quote: stale cached price used")
        except ProviderError as exc:
            errors.append(f"{holding.ticker} quote: {_short_error(exc)}")
        try:
            market_data.get_or_refresh_company_profile(db, holding.ticker)
        except ProviderError as exc:
            errors.append(f"{holding.ticker} profile: {_short_error(exc)}")

    portfolio = get_current_user_portfolio(db, current_user)
    logger.info("Market refresh completed user_id=%s errors=%s", current_user.id, len(errors))
    return portfolio_with_market_context(db, portfolio, _refresh_message(errors))


@router.post("/refresh/{ticker}", response_model=PortfolioRead)
def refresh_ticker(
    ticker: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    portfolio = get_current_user_portfolio(db, current_user)
    symbol = ticker.upper()
    if not any(holding.ticker == symbol for holding in portfolio.holdings):
        logger.warning("Ticker refresh rejected user_id=%s ticker=%s reason=not_in_portfolio", current_user.id, symbol)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticker not in portfolio.")

    errors = []
    logger.info("Ticker refresh started user_id=%s ticker=%s", current_user.id, symbol)
    try:
        _, warning = market_data.get_quote_with_stale_fallback(db, symbol)
        if warning:
            errors.append("quote: stale cached price used")
    except ProviderError as exc:
        errors.append(f"quote: {_short_error(exc)}")
    try:
        market_data.get_or_refresh_company_profile(db, symbol)
    except ProviderError as exc:
        errors.append(f"profile: {_short_error(exc)}")

    portfolio = get_current_user_portfolio(db, current_user)
    message = f"{symbol} market data refreshed." if not errors else f"{symbol}: {', '.join(errors)}."
    logger.info("Ticker refresh completed user_id=%s ticker=%s errors=%s", current_user.id, symbol, len(errors))
    return portfolio_with_market_context(db, portfolio, message)
