from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models import CompanyProfile, HistoricalPrice, MarketQuote
from app.services.providers import ProviderError, get_market_data_provider

QUOTE_MAX_AGE = timedelta(hours=24)
PROFILE_MAX_AGE = timedelta(days=90)
HISTORY_MAX_AGE = timedelta(hours=24)
logger = get_logger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _is_stale(fetched_at: datetime | None, max_age: timedelta) -> bool:
    if fetched_at is None:
        return True
    return _now() - _as_aware(fetched_at) > max_age


def refresh_quote(db: Session, ticker: str) -> MarketQuote:
    provider = get_market_data_provider()
    logger.info("Refreshing quote ticker=%s provider=%s", ticker.upper(), provider.name)
    data = provider.get_quote(ticker)
    quote = db.scalar(select(MarketQuote).where(MarketQuote.ticker == data["ticker"]))
    if quote is None:
        quote = MarketQuote(ticker=data["ticker"])
        db.add(quote)

    quote.current_price = data["current_price"]
    quote.previous_close = data["previous_close"]
    quote.price_timestamp = _now()
    quote.provider = provider.name
    quote.fetched_at = _now()
    quote.raw_response = data["raw_response"]
    db.commit()
    db.refresh(quote)
    logger.info("Quote refreshed ticker=%s provider=%s", quote.ticker, provider.name)
    return quote


def get_or_refresh_quote(db: Session, ticker: str) -> MarketQuote:
    symbol = ticker.upper()
    quote = db.scalar(select(MarketQuote).where(MarketQuote.ticker == symbol))
    if quote is not None and not _is_stale(quote.fetched_at, QUOTE_MAX_AGE):
        return quote
    return refresh_quote(db, symbol)


def get_quote_with_stale_fallback(db: Session, ticker: str) -> tuple[MarketQuote, str | None]:
    symbol = ticker.upper()
    quote = db.scalar(select(MarketQuote).where(MarketQuote.ticker == symbol))
    if quote is not None and not _is_stale(quote.fetched_at, QUOTE_MAX_AGE):
        return quote, None

    try:
        return refresh_quote(db, symbol), None
    except ProviderError as exc:
        if quote is None:
            logger.warning("Quote refresh failed with no cached fallback ticker=%s code=%s", symbol, exc.code)
            raise
        logger.warning("Quote refresh failed, using cached quote ticker=%s code=%s", symbol, exc.code)
        return (
            quote,
            f"{symbol} quote refresh failed, so the latest cached price is being used.",
        )


def refresh_company_profile(db: Session, ticker: str) -> CompanyProfile:
    provider = get_market_data_provider()
    logger.info("Refreshing company profile ticker=%s provider=%s", ticker.upper(), provider.name)
    data = provider.get_company_profile(ticker)
    profile = db.scalar(select(CompanyProfile).where(CompanyProfile.ticker == data["ticker"]))
    if profile is None:
        profile = CompanyProfile(ticker=data["ticker"])
        db.add(profile)

    profile.company_name = data["company_name"]
    profile.sector = data["sector"]
    profile.industry = data["industry"]
    profile.exchange = data["exchange"]
    profile.currency = data["currency"]
    profile.market_cap = data["market_cap"]
    profile.provider = provider.name
    profile.fetched_at = _now()
    profile.raw_response = data["raw_response"]
    db.commit()
    db.refresh(profile)
    logger.info("Company profile refreshed ticker=%s provider=%s", profile.ticker, provider.name)
    return profile


def get_or_refresh_company_profile(db: Session, ticker: str) -> CompanyProfile:
    symbol = ticker.upper()
    profile = db.scalar(select(CompanyProfile).where(CompanyProfile.ticker == symbol))
    if (
        profile is not None
        and profile.company_name
        and profile.sector
        and not _is_stale(profile.fetched_at, PROFILE_MAX_AGE)
    ):
        return profile
    return refresh_company_profile(db, symbol)


def refresh_historical_prices(db: Session, ticker: str) -> int:
    provider = get_market_data_provider()
    logger.info("Refreshing historical prices ticker=%s provider=%s", ticker.upper(), provider.name)
    rows = provider.get_historical_prices(ticker)
    count = 0
    for row in rows:
        statement = pg_insert(HistoricalPrice).values(
            ticker=row["ticker"],
            date=row["date"],
            open=row["open"],
            high=row["high"],
            low=row["low"],
            close=row["close"],
            adjusted_close=row["adjusted_close"],
            volume=row["volume"],
            provider=provider.name,
            fetched_at=_now(),
        )
        statement = statement.on_conflict_do_update(
            index_elements=["ticker", "date"],
            set_={
                "open": statement.excluded.open,
                "high": statement.excluded.high,
                "low": statement.excluded.low,
                "close": statement.excluded.close,
                "adjusted_close": statement.excluded.adjusted_close,
                "volume": statement.excluded.volume,
                "provider": statement.excluded.provider,
                "fetched_at": statement.excluded.fetched_at,
            },
        )
        db.execute(statement)
        count += 1
    db.commit()
    logger.info("Historical prices refreshed ticker=%s rows=%s provider=%s", ticker.upper(), count, provider.name)
    return count


def get_or_refresh_historical_prices(db: Session, ticker: str) -> int:
    symbol = ticker.upper()
    latest_fetch = db.scalar(
        select(HistoricalPrice.fetched_at)
        .where(HistoricalPrice.ticker == symbol)
        .order_by(HistoricalPrice.fetched_at.desc())
        .limit(1)
    )
    if latest_fetch is not None and not _is_stale(latest_fetch, HISTORY_MAX_AGE):
        return db.scalar(
            select(func.count()).select_from(HistoricalPrice).where(HistoricalPrice.ticker == symbol)
        ) or 0
    return refresh_historical_prices(db, symbol)


def get_quotes(db: Session, tickers: list[str]) -> dict[str, MarketQuote]:
    if not tickers:
        return {}
    quotes = db.scalars(select(MarketQuote).where(MarketQuote.ticker.in_(tickers))).all()
    return {quote.ticker: quote for quote in quotes}


def get_profiles(db: Session, tickers: list[str]) -> dict[str, CompanyProfile]:
    if not tickers:
        return {}
    profiles = db.scalars(select(CompanyProfile).where(CompanyProfile.ticker.in_(tickers))).all()
    return {profile.ticker: profile for profile in profiles}


def quote_price_or_fallback(quote: MarketQuote | None, fallback: Decimal) -> Decimal:
    return quote.current_price if quote is not None else fallback
