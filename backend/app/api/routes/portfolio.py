from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.logging import get_logger
from app.db.session import get_db
from app.models import Holding, User
from app.schemas import HoldingCreate, HoldingUpdate, PortfolioRead
from app.services import market_data
from app.services.portfolio_context import get_current_user_portfolio, portfolio_with_market_context
from app.services.providers import ProviderError

router = APIRouter(prefix="/api", tags=["portfolio"])
logger = get_logger(__name__)


def _short_market_data_error(exc: ProviderError) -> str:
    labels = {
        "rate_limited": "market data is busy, profile details will update later.",
        "missing_api_key": "market data is not configured.",
        "premium_required": "this profile needs a higher market-data plan.",
        "profile_unavailable": "profile details are not available for this ticker.",
        "quote_unavailable": "price is not available for this ticker.",
        "provider_unavailable": "market data is temporarily unavailable.",
    }
    return labels.get(exc.code, str(exc))


@router.get("/portfolio", response_model=PortfolioRead)
def read_portfolio(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    portfolio = get_current_user_portfolio(db, current_user)
    logger.debug("Portfolio read user_id=%s portfolio_id=%s", current_user.id, portfolio.id)
    return portfolio_with_market_context(db, portfolio)


@router.post("/holdings", response_model=PortfolioRead, status_code=status.HTTP_201_CREATED)
def create_holding(
    payload: HoldingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    portfolio = get_current_user_portfolio(db, current_user)
    logger.info("Create holding requested user_id=%s portfolio_id=%s ticker=%s", current_user.id, portfolio.id, payload.ticker)
    existing = db.scalar(
        select(Holding).where(
            Holding.portfolio_id == portfolio.id,
            Holding.ticker == payload.ticker,
        )
    )
    if existing is not None:
        logger.warning("Create holding rejected duplicate user_id=%s ticker=%s", current_user.id, payload.ticker)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This ticker already exists in the portfolio. Edit the existing holding instead.",
    )

    try:
        quote, quote_message = market_data.get_quote_with_stale_fallback(db, payload.ticker)
        market_data_messages = [quote_message] if quote_message else []
        try:
            market_data.get_or_refresh_company_profile(db, payload.ticker)
        except ProviderError as exc:
            market_data_messages.append(
                "Some company details are missing because "
                f"{_short_market_data_error(exc)}"
            )
        market_data_message = (
            f"Holding added. {' '.join(market_data_messages)}" if market_data_messages else None
        )
    except ProviderError as exc:
        logger.warning("Create holding failed market data user_id=%s ticker=%s code=%s", current_user.id, payload.ticker, exc.code)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Could not add holding because "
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
    logger.info("Holding created user_id=%s portfolio_id=%s ticker=%s", current_user.id, portfolio.id, payload.ticker)

    portfolio = get_current_user_portfolio(db, current_user)
    return portfolio_with_market_context(db, portfolio, market_data_message)


@router.patch("/holdings/{holding_id}", response_model=PortfolioRead)
def update_holding(
    holding_id: int,
    payload: HoldingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    portfolio = get_current_user_portfolio(db, current_user)
    logger.info("Update holding requested user_id=%s portfolio_id=%s holding_id=%s", current_user.id, portfolio.id, holding_id)
    holding = db.scalar(
        select(Holding).where(Holding.id == holding_id, Holding.portfolio_id == portfolio.id)
    )
    if holding is None:
        logger.warning("Update holding rejected not_found user_id=%s holding_id=%s", current_user.id, holding_id)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Holding not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(holding, field, value)

    db.commit()
    logger.info("Holding updated user_id=%s portfolio_id=%s holding_id=%s", current_user.id, portfolio.id, holding_id)

    portfolio = get_current_user_portfolio(db, current_user)
    return portfolio_with_market_context(db, portfolio)


@router.delete("/holdings/{holding_id}", response_model=PortfolioRead)
def delete_holding(
    holding_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    portfolio = get_current_user_portfolio(db, current_user)
    logger.info("Delete holding requested user_id=%s portfolio_id=%s holding_id=%s", current_user.id, portfolio.id, holding_id)
    holding = db.scalar(
        select(Holding).where(Holding.id == holding_id, Holding.portfolio_id == portfolio.id)
    )
    if holding is None:
        logger.warning("Delete holding rejected not_found user_id=%s holding_id=%s", current_user.id, holding_id)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Holding not found.")

    db.delete(holding)
    db.commit()
    logger.info("Holding deleted user_id=%s portfolio_id=%s holding_id=%s", current_user.id, portfolio.id, holding_id)

    portfolio = get_current_user_portfolio(db, current_user)
    return portfolio_with_market_context(db, portfolio)
