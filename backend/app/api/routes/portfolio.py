from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models import Holding, Portfolio
from app.schemas import HoldingCreate, HoldingUpdate, PortfolioRead
from app.services import market_data
from app.services.alpha_vantage_provider import MarketDataError
from app.services.portfolio_calculator import build_portfolio_response

router = APIRouter(prefix="/api", tags=["portfolio"])


def _short_market_data_error(exc: MarketDataError) -> str:
    labels = {
        "rate_limited": "Alpha Vantage rate limit reached. Try again later.",
        "missing_api_key": "Alpha Vantage API key is missing.",
        "premium_required": "Alpha Vantage endpoint requires a premium plan.",
        "profile_unavailable": "Company profile is unavailable for this ticker.",
        "quote_unavailable": "Quote is unavailable for this ticker.",
    }
    return labels.get(exc.code, str(exc))


def get_demo_portfolio(db: Session) -> Portfolio:
    portfolio = db.scalar(
        select(Portfolio).options(selectinload(Portfolio.holdings)).order_by(Portfolio.id).limit(1)
    )
    if portfolio is None:
        portfolio = Portfolio(name="Demo Portfolio", base_currency="USD")
        db.add(portfolio)
        db.commit()
        db.refresh(portfolio)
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


@router.get("/portfolio", response_model=PortfolioRead)
def read_portfolio(db: Session = Depends(get_db)) -> dict:
    portfolio = get_demo_portfolio(db)
    return portfolio_with_market_context(db, portfolio)


@router.post("/holdings", response_model=PortfolioRead, status_code=status.HTTP_201_CREATED)
def create_holding(payload: HoldingCreate, db: Session = Depends(get_db)) -> dict:
    portfolio = get_demo_portfolio(db)
    existing = db.scalar(
        select(Holding).where(
            Holding.portfolio_id == portfolio.id,
            Holding.ticker == payload.ticker,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This ticker already exists in the portfolio. Edit the existing holding instead.",
    )

    try:
        quote = market_data.get_or_refresh_quote(db, payload.ticker)
        try:
            market_data.get_or_refresh_company_profile(db, payload.ticker)
        except MarketDataError as exc:
            market_data_message = (
                f"Holding added, but company profile was not refreshed: "
                f"{_short_market_data_error(exc)}"
            )
        else:
            market_data_message = "Holding added with cached or refreshed market data."
    except MarketDataError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Could not add holding because market price was not fetched: "
                f"{_short_market_data_error(exc)}"
            ),
        )

    holding = Holding(
        portfolio_id=portfolio.id,
        ticker=payload.ticker,
        quantity=payload.quantity,
        average_cost=payload.average_cost,
        mock_current_price=quote.current_price,
    )
    db.add(holding)
    db.commit()

    portfolio = get_demo_portfolio(db)
    return portfolio_with_market_context(db, portfolio, market_data_message)


@router.patch("/holdings/{holding_id}", response_model=PortfolioRead)
def update_holding(
    holding_id: int,
    payload: HoldingUpdate,
    db: Session = Depends(get_db),
) -> dict:
    portfolio = get_demo_portfolio(db)
    holding = db.scalar(
        select(Holding).where(Holding.id == holding_id, Holding.portfolio_id == portfolio.id)
    )
    if holding is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Holding not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(holding, field, value)

    db.commit()

    portfolio = get_demo_portfolio(db)
    return portfolio_with_market_context(db, portfolio)


@router.delete("/holdings/{holding_id}", response_model=PortfolioRead)
def delete_holding(holding_id: int, db: Session = Depends(get_db)) -> dict:
    portfolio = get_demo_portfolio(db)
    holding = db.scalar(
        select(Holding).where(Holding.id == holding_id, Holding.portfolio_id == portfolio.id)
    )
    if holding is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Holding not found.")

    db.delete(holding)
    db.commit()

    portfolio = get_demo_portfolio(db)
    return portfolio_with_market_context(db, portfolio)
