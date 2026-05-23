from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from math import sqrt
from statistics import stdev
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models import CompanyProfile, HistoricalPrice, MarketQuote, Portfolio
from app.services import market_data
from app.services.providers import ProviderError
from app.services.risk_config import (
    METRIC_DESCRIPTIONS,
    RISK_THRESHOLDS,
    SEVERITY,
    RiskLabel,
    RiskMetricKey,
)

settings = get_settings()
logger = get_logger(__name__)


def _to_float(value: Decimal | int | float | None) -> float | None:
    return float(value) if value is not None else None


def risk_label(metric: RiskMetricKey, value: Decimal | float | None) -> RiskLabel:
    if value is None:
        return "unavailable"

    numeric = Decimal(str(value))
    config = RISK_THRESHOLDS[metric]
    for threshold, label in config.thresholds:
        if config.direction == "higher_is_riskier" and numeric >= threshold:
            return label
        if config.direction == "lower_is_riskier" and numeric <= threshold:
            return label
    return "low"


def overall_label(labels: list[RiskLabel]) -> RiskLabel:
    usable = [label for label in labels if label in SEVERITY and label != "unavailable"]
    if not usable:
        return "unavailable"
    return max(usable, key=lambda label: SEVERITY[label])


def daily_returns(values: list[Decimal]) -> list[Decimal]:
    returns: list[Decimal] = []
    for previous, current in zip(values, values[1:], strict=False):
        if previous > 0:
            returns.append((current - previous) / previous)
    return returns


def annualized_volatility(
    values: list[Decimal],
    trading_days_per_year: int = settings.risk_trading_days_per_year,
) -> Decimal | None:
    returns = daily_returns(values)
    if len(returns) < 2:
        return None
    return Decimal(str(stdev(float(value) for value in returns) * sqrt(trading_days_per_year)))


def maximum_drawdown(values: list[Decimal]) -> Decimal | None:
    if len(values) < 2:
        return None

    peak = values[0]
    worst = Decimal("0")
    for value in values:
        if value > peak:
            peak = value
        if peak > 0:
            drawdown = (value - peak) / peak
            if drawdown < worst:
                worst = drawdown
    return worst


def build_portfolio_value_series(
    quantities: dict[str, Decimal],
    historical_prices: dict[str, list[tuple[date, Decimal]]],
) -> list[tuple[date, Decimal]]:
    values_by_date: dict[date, Decimal] = defaultdict(lambda: Decimal("0"))
    for ticker, rows in historical_prices.items():
        quantity = quantities.get(ticker, Decimal("0"))
        if quantity <= 0:
            continue
        for price_date, close in rows:
            values_by_date[price_date] += quantity * close
    return sorted(values_by_date.items(), key=lambda item: item[0])


def _metric(value: Decimal | float | None, label: RiskLabel, description: str) -> dict[str, Any]:
    return {"value": _to_float(value), "label": label, "description": description}


def _holding_market_values(
    portfolio: Portfolio,
    quotes: dict[str, MarketQuote],
) -> dict[str, Decimal]:
    values: dict[str, Decimal] = {}
    for holding in portfolio.holdings:
        quote = quotes.get(holding.ticker)
        current_price = quote.current_price if quote is not None else holding.mock_current_price
        values[holding.ticker] = holding.quantity * current_price
    return values


def _sector_exposure(
    market_values: dict[str, Decimal],
    profiles: dict[str, CompanyProfile],
    total_value: Decimal,
) -> list[dict[str, Any]]:
    sector_values: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for ticker, value in market_values.items():
        profile = profiles.get(ticker)
        sector = profile.sector if profile and profile.sector else "Unclassified"
        sector_values[sector] += value

    rows = []
    for sector, value in sorted(sector_values.items(), key=lambda item: item[1], reverse=True):
        rows.append(
            {
                "sector": sector,
                "market_value": _to_float(value),
                "weight": _to_float(value / total_value if total_value > 0 else Decimal("0")),
            }
        )
    return rows


def _historical_rows_by_ticker(
    db: Session,
    tickers: list[str],
    start_date: date,
) -> dict[str, list[tuple[date, Decimal]]]:
    if not tickers:
        return {}

    rows = db.execute(
        select(HistoricalPrice.ticker, HistoricalPrice.date, HistoricalPrice.adjusted_close)
        .where(HistoricalPrice.ticker.in_(tickers))
        .where(HistoricalPrice.date >= start_date)
        .where(HistoricalPrice.adjusted_close.is_not(None))
        .order_by(HistoricalPrice.ticker, HistoricalPrice.date)
    ).all()

    grouped: dict[str, list[tuple[date, Decimal]]] = defaultdict(list)
    for ticker, price_date, close in rows:
        grouped[ticker].append((price_date, close))
    return dict(grouped)


def _holding_recent_returns(
    market_values: dict[str, Decimal],
    historical_prices: dict[str, list[tuple[date, Decimal]]],
) -> list[dict[str, Any]]:
    total_value = sum(market_values.values(), Decimal("0"))
    rows = []
    for ticker, market_value in market_values.items():
        prices = historical_prices.get(ticker, [])
        recent_return = None
        if len(prices) >= 2 and prices[0][1] > 0:
            recent_return = (prices[-1][1] - prices[0][1]) / prices[0][1]
        rows.append(
            {
                "ticker": ticker,
                "market_value": _to_float(market_value),
                "weight": _to_float(market_value / total_value if total_value > 0 else Decimal("0")),
                "recent_return": _to_float(recent_return),
            }
        )
    return sorted(rows, key=lambda row: row["weight"], reverse=True)


def _history_coverage(
    market_values: dict[str, Decimal],
    historical_prices: dict[str, list[tuple[date, Decimal]]],
    total_value: Decimal,
) -> tuple[Decimal, list[str], list[str]]:
    if total_value <= 0:
        return Decimal("0"), [], []

    usable_tickers = []
    limited_tickers = []
    covered_value = Decimal("0")
    for ticker, market_value in market_values.items():
        if len(historical_prices.get(ticker, [])) >= 2:
            usable_tickers.append(ticker)
            covered_value += market_value
        else:
            limited_tickers.append(ticker)

    return covered_value / total_value, sorted(usable_tickers), sorted(limited_tickers)


def _pct(value: Decimal) -> str:
    return f"{(value * Decimal('100')).quantize(Decimal('1'))}%"


def build_risk_snapshot(
    db: Session,
    portfolio: Portfolio,
    lookback_days: int = settings.risk_lookback_days,
) -> dict[str, Any]:
    today = date.today()
    start_date = today - timedelta(days=lookback_days)
    tickers = [holding.ticker for holding in portfolio.holdings]
    data_warnings: list[str] = []

    for ticker in tickers:
        try:
            market_data.get_or_refresh_historical_prices(db, ticker)
        except ProviderError as exc:
            logger.warning("Historical price refresh failed ticker=%s code=%s", ticker, exc.code)
            data_warnings.append(f"{ticker} price history is unavailable.")

    quotes = market_data.get_quotes(db, tickers)
    profiles = market_data.get_profiles(db, tickers)
    market_values = _holding_market_values(portfolio, quotes)
    total_value = sum(market_values.values(), Decimal("0"))

    if total_value <= 0:
        logger.warning("Risk snapshot unavailable portfolio_id=%s reason=no_market_value", portfolio.id)
        return _empty_snapshot(portfolio.id, today, lookback_days, ["Portfolio has no market value."])

    weights = sorted((value / total_value for value in market_values.values()), reverse=True)
    largest_weight = weights[0] if weights else Decimal("0")
    top_three_weight = sum(weights[:3], Decimal("0"))

    historical_prices = _historical_rows_by_ticker(db, tickers, start_date)
    history_coverage, _, limited_history_tickers = _history_coverage(
        market_values,
        historical_prices,
        total_value,
    )
    if limited_history_tickers:
        tickers_text = ", ".join(limited_history_tickers)
        data_warnings.append(
            f"Price history is incomplete for {tickers_text}; historical risk metrics may exclude "
            "those holdings."
        )

    quantities = {holding.ticker: holding.quantity for holding in portfolio.holdings}
    minimum_coverage = Decimal(str(settings.risk_history_min_coverage))
    if history_coverage >= minimum_coverage:
        usable_history = {
            ticker: rows for ticker, rows in historical_prices.items() if len(rows) >= 2
        }
        value_series = build_portfolio_value_series(quantities, usable_history)
        series_values = [value for _, value in value_series]
        volatility = annualized_volatility(series_values)
        drawdown = maximum_drawdown(series_values)
        if limited_history_tickers:
            data_warnings.append(
                f"Historical risk coverage is {_pct(history_coverage)} of portfolio value; "
                "volatility and drawdown are partial estimates."
            )
    else:
        volatility = None
        drawdown = None
        logger.warning(
            "Risk history coverage below threshold portfolio_id=%s coverage=%s minimum=%s",
            portfolio.id,
            history_coverage,
            minimum_coverage,
        )
        data_warnings.append(
            f"Volatility and drawdown are unavailable because only {_pct(history_coverage)} of "
            f"portfolio value has usable price history; at least {_pct(minimum_coverage)} is required."
        )

    holding_risk = _holding_recent_returns(market_values, historical_prices)
    holdings_with_returns = [row for row in holding_risk if row["recent_return"] is not None]
    worst_holding = min(holdings_with_returns, key=lambda row: row["recent_return"], default=None)

    concentration_label = risk_label("largest_holding", largest_weight)
    top_three_label = risk_label("top_three", top_three_weight)
    volatility_label = risk_label("volatility", volatility)
    drawdown_label = risk_label("drawdown", drawdown)

    snapshot = {
        "portfolio_id": portfolio.id,
        "as_of_date": today,
        "lookback_days": lookback_days,
        "overall_label": overall_label(
            [concentration_label, top_three_label, volatility_label, drawdown_label]
        ),
        "top_holding_concentration": _metric(
            largest_weight,
            concentration_label,
            METRIC_DESCRIPTIONS["largest_holding"],
        ),
        "top_three_concentration": _metric(
            top_three_weight,
            top_three_label,
            METRIC_DESCRIPTIONS["top_three"],
        ),
        "annualized_volatility": _metric(
            volatility,
            volatility_label,
            f"{METRIC_DESCRIPTIONS['volatility']} Window: {lookback_days} calendar days.",
        ),
        "maximum_drawdown": _metric(
            drawdown,
            drawdown_label,
            f"{METRIC_DESCRIPTIONS['drawdown']} Window: {lookback_days} calendar days.",
        ),
        "worst_recent_holding": worst_holding,
        "sector_exposure": _sector_exposure(market_values, profiles, total_value),
        "holding_risk": holding_risk,
        "data_warnings": sorted(set(data_warnings)),
    }
    logger.info(
        "Risk snapshot built portfolio_id=%s overall_label=%s history_coverage=%s warnings=%s",
        portfolio.id,
        snapshot["overall_label"],
        history_coverage,
        len(snapshot["data_warnings"]),
    )
    return snapshot


def _empty_snapshot(
    portfolio_id: int,
    as_of_date: date,
    lookback_days: int,
    warnings: list[str],
) -> dict[str, Any]:
    unavailable = _metric(None, "unavailable", "Not enough portfolio data to calculate this metric.")
    return {
        "portfolio_id": portfolio_id,
        "as_of_date": as_of_date,
        "lookback_days": lookback_days,
        "overall_label": "unavailable",
        "top_holding_concentration": unavailable,
        "top_three_concentration": unavailable,
        "annualized_volatility": unavailable,
        "maximum_drawdown": unavailable,
        "worst_recent_holding": None,
        "sector_exposure": [],
        "holding_risk": [],
        "data_warnings": warnings,
    }
