from decimal import Decimal
from typing import Any

from app.models import CompanyProfile, MarketQuote, Portfolio


def _to_float(value: Decimal | int | float | None) -> float | None:
    return float(value) if value is not None else None


def build_portfolio_response(
    portfolio: Portfolio,
    quotes: dict[str, MarketQuote] | None = None,
    profiles: dict[str, CompanyProfile] | None = None,
    market_data_message: str | None = None,
) -> dict[str, Any]:
    quotes = quotes or {}
    profiles = profiles or {}
    holdings = list(portfolio.holdings)

    prices: dict[int, Decimal] = {}
    for holding in holdings:
        quote = quotes.get(holding.ticker)
        prices[holding.id] = quote.current_price if quote is not None else holding.mock_current_price

    market_values = {holding.id: holding.quantity * prices[holding.id] for holding in holdings}
    total_value = sum(market_values.values(), Decimal("0"))
    total_cost = sum(holding.quantity * holding.average_cost for holding in holdings)
    total_unrealized_pl = total_value - total_cost
    total_unrealized_pl_pct = total_unrealized_pl / total_cost if total_cost > 0 else Decimal("0")

    holding_rows = []
    for holding in sorted(holdings, key=lambda item: item.ticker):
        quote = quotes.get(holding.ticker)
        profile = profiles.get(holding.ticker)
        current_price = prices[holding.id]
        market_value = market_values[holding.id]
        unrealized_pl = holding.quantity * (current_price - holding.average_cost)
        unrealized_pl_pct = (
            (current_price - holding.average_cost) / holding.average_cost
            if holding.average_cost > 0
            else Decimal("0")
        )
        weight = market_value / total_value if total_value > 0 else Decimal("0")
        previous_close = quote.previous_close if quote is not None else None
        day_change_pct = (
            (current_price - previous_close) / previous_close
            if previous_close is not None and previous_close > 0
            else None
        )
        holding_rows.append(
            {
                "id": holding.id,
                "ticker": holding.ticker,
                "company_name": profile.company_name if profile else None,
                "sector": profile.sector if profile else None,
                "quantity": _to_float(holding.quantity),
                "average_cost": _to_float(holding.average_cost),
                "mock_current_price": _to_float(holding.mock_current_price),
                "current_price": _to_float(current_price),
                "price_source": quote.provider if quote is not None else "manual_fallback",
                "previous_close": _to_float(previous_close),
                "day_change_pct": _to_float(day_change_pct),
                "price_updated_at": quote.fetched_at if quote is not None else None,
                "market_value": _to_float(market_value),
                "unrealized_pl": _to_float(unrealized_pl),
                "unrealized_pl_pct": _to_float(unrealized_pl_pct),
                "weight": _to_float(weight),
                "created_at": holding.created_at,
                "updated_at": holding.updated_at,
            }
        )

    largest = max(holding_rows, key=lambda row: row["weight"], default=None)

    return {
        "id": portfolio.id,
        "name": portfolio.name,
        "base_currency": portfolio.base_currency,
        "summary": {
            "total_value": _to_float(total_value),
            "total_unrealized_pl": _to_float(total_unrealized_pl),
            "total_unrealized_pl_pct": _to_float(total_unrealized_pl_pct),
            "holdings_count": len(holding_rows),
            "largest_holding_ticker": largest["ticker"] if largest else None,
            "largest_holding_weight": largest["weight"] if largest else 0,
        },
        "holdings": holding_rows,
        "market_data_message": market_data_message,
    }
