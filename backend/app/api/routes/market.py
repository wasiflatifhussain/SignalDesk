from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import get_db
from app.models import User
from app.schemas import PortfolioRead
from app.services import market_data
from app.services.portfolio_context import get_current_user_portfolio, portfolio_with_market_context
from app.services.providers import ProviderError
from app.services.usage_limiter import (
    UsageAction,
    UsageLimitExceeded,
    ensure_usage_allowed,
    latest_usage_event,
    record_usage_event,
    seconds_until_usage_cooldown_reset,
    usage_limit_error_detail,
)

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


def _cooldown_message(scope: str, seconds_remaining: int) -> str:
    if seconds_remaining <= 0:
        return f"{scope} market data was refreshed recently. Stored data is being shown."
    return (
        f"{scope} market data was refreshed recently. Stored data is being shown; "
        f"try another manual refresh in about {seconds_remaining} seconds."
    )


def _market_refresh_cooldown_remaining(
    db: Session,
    *,
    user_id: int,
    resource_type: str,
    resource_id: int | str,
) -> int:
    settings = get_settings()
    latest_event = latest_usage_event(
        db,
        user_id=user_id,
        action_type=UsageAction.MARKET_REFRESH,
        resource_type=resource_type,
        resource_id=resource_id,
    )
    return seconds_until_usage_cooldown_reset(
        latest_event,
        cooldown_seconds=settings.usage_market_refresh_cooldown_seconds,
    )


@router.post("/refresh", response_model=PortfolioRead)
def refresh_market_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    portfolio = get_current_user_portfolio(db, current_user)
    if not portfolio.holdings:
        logger.info("Market refresh skipped user_id=%s reason=no_holdings", current_user.id)
        return portfolio_with_market_context(db, portfolio, "No holdings to refresh.")
    cooldown_remaining = _market_refresh_cooldown_remaining(
        db,
        user_id=current_user.id,
        resource_type="portfolio",
        resource_id=portfolio.id,
    )
    if cooldown_remaining > 0:
        logger.info(
            "Market refresh skipped user_id=%s reason=cooldown seconds_remaining=%s",
            current_user.id,
            cooldown_remaining,
        )
        return portfolio_with_market_context(
            db,
            portfolio,
            _cooldown_message("Portfolio", cooldown_remaining),
        )
    try:
        ensure_usage_allowed(db, user_id=current_user.id, action_type=UsageAction.MARKET_REFRESH)
    except UsageLimitExceeded as exc:
        logger.info(
            "Market refresh rejected user_id=%s reason=usage_limit scope=%s used=%s limit=%s",
            current_user.id,
            exc.status.scope,
            exc.status.used,
            exc.status.limit,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=usage_limit_error_detail(exc.status),
        ) from exc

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
    record_usage_event(
        db,
        user_id=current_user.id,
        action_type=UsageAction.MARKET_REFRESH,
        resource_type="portfolio",
        resource_id=portfolio.id,
        provider="alpha_vantage",
        metadata={"holdings": len(portfolio.holdings), "errors": len(errors)},
    )
    db.commit()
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
    cooldown_remaining = _market_refresh_cooldown_remaining(
        db,
        user_id=current_user.id,
        resource_type="ticker",
        resource_id=symbol,
    )
    if cooldown_remaining > 0:
        logger.info(
            "Ticker refresh skipped user_id=%s ticker=%s reason=cooldown seconds_remaining=%s",
            current_user.id,
            symbol,
            cooldown_remaining,
        )
        return portfolio_with_market_context(
            db,
            portfolio,
            _cooldown_message(symbol, cooldown_remaining),
        )
    try:
        ensure_usage_allowed(db, user_id=current_user.id, action_type=UsageAction.MARKET_REFRESH)
    except UsageLimitExceeded as exc:
        logger.info(
            "Ticker refresh rejected user_id=%s ticker=%s reason=usage_limit scope=%s used=%s limit=%s",
            current_user.id,
            symbol,
            exc.status.scope,
            exc.status.used,
            exc.status.limit,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=usage_limit_error_detail(exc.status),
        ) from exc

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
    record_usage_event(
        db,
        user_id=current_user.id,
        action_type=UsageAction.MARKET_REFRESH,
        resource_type="ticker",
        resource_id=symbol,
        provider="alpha_vantage",
        metadata={"errors": len(errors)},
    )
    db.commit()
    logger.info("Ticker refresh completed user_id=%s ticker=%s errors=%s", current_user.id, symbol, len(errors))
    return portfolio_with_market_context(db, portfolio, message)
