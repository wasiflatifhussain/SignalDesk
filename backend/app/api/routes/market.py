from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.routes.portfolio import get_demo_portfolio, portfolio_with_market_context
from app.db.session import get_db
from app.schemas import PortfolioRead
from app.services import market_data
from app.services.alpha_vantage_provider import MarketDataError

router = APIRouter(prefix="/api/market", tags=["market data"])


@router.post("/refresh", response_model=PortfolioRead)
def refresh_market_data(db: Session = Depends(get_db)) -> dict:
    portfolio = get_demo_portfolio(db)
    if not portfolio.holdings:
        return portfolio_with_market_context(db, portfolio, "No holdings to refresh.")

    errors = []
    for holding in portfolio.holdings:
        try:
            market_data.get_or_refresh_quote(db, holding.ticker)
        except MarketDataError as exc:
            errors.append(f"{holding.ticker} quote: {exc}")
        try:
            market_data.get_or_refresh_company_profile(db, holding.ticker)
        except MarketDataError as exc:
            errors.append(f"{holding.ticker} profile: {exc}")

    portfolio = get_demo_portfolio(db)
    message = "Market data refreshed."
    if errors:
        message = "Some market data could not be refreshed: " + " | ".join(errors[:3])
        if len(errors) > 3:
            message += f" | +{len(errors) - 3} more"
    return portfolio_with_market_context(db, portfolio, message)


@router.post("/refresh/{ticker}", response_model=PortfolioRead)
def refresh_ticker(ticker: str, db: Session = Depends(get_db)) -> dict:
    portfolio = get_demo_portfolio(db)
    symbol = ticker.upper()
    if not any(holding.ticker == symbol for holding in portfolio.holdings):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticker not in portfolio.")

    errors = []
    try:
        market_data.get_or_refresh_quote(db, symbol)
    except MarketDataError as exc:
        errors.append(f"quote: {exc}")
    try:
        market_data.get_or_refresh_company_profile(db, symbol)
    except MarketDataError as exc:
        errors.append(f"profile: {exc}")

    portfolio = get_demo_portfolio(db)
    message = f"{symbol} market data refreshed." if not errors else f"{symbol}: {' | '.join(errors)}"
    return portfolio_with_market_context(db, portfolio, message)
