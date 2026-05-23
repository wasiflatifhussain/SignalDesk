from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models import Portfolio, User
from app.services import market_data
from app.services.portfolio_calculator import build_portfolio_response

logger = get_logger(__name__)


def get_current_user_portfolio(db: Session, user: User) -> Portfolio:
    portfolio = db.scalar(
        select(Portfolio)
        .options(selectinload(Portfolio.holdings))
        .where(Portfolio.user_id == user.id)
        .order_by(Portfolio.id)
        .limit(1)
    )
    if portfolio is None:
        settings = get_settings()
        logger.info("Creating default portfolio for user_id=%s", user.id)
        portfolio = Portfolio(
            user_id=user.id,
            name=settings.default_portfolio_name,
            base_currency="USD",
        )
        db.add(portfolio)
        db.commit()
        db.refresh(portfolio)
        portfolio = db.scalar(
            select(Portfolio)
            .options(selectinload(Portfolio.holdings))
            .where(Portfolio.id == portfolio.id)
        )
    if portfolio is None:
        raise RuntimeError("Could not load current user's portfolio.")
    return portfolio


def portfolio_with_market_context(
    db: Session,
    portfolio: Portfolio,
    market_data_message: str | None = None,
) -> dict:
    tickers = [holding.ticker for holding in portfolio.holdings]
    quotes = market_data.get_quotes(db, tickers)
    profiles = market_data.get_profiles(db, tickers)
    return build_portfolio_response(portfolio, quotes, profiles, market_data_message)
