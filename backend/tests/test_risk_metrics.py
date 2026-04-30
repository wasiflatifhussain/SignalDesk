from datetime import date
from decimal import Decimal

import pytest

from app.services.risk_metrics import (
    annualized_volatility,
    build_portfolio_value_series,
    daily_returns,
    maximum_drawdown,
    overall_label,
    risk_label,
)


def test_daily_returns_handles_normal_price_series() -> None:
    values = [Decimal("100"), Decimal("110"), Decimal("99")]

    assert daily_returns(values) == [Decimal("0.1"), Decimal("-0.1")]


def test_annualized_volatility_requires_multiple_returns() -> None:
    assert annualized_volatility([Decimal("100")]) is None
    assert annualized_volatility([Decimal("100"), Decimal("101")]) is None


def test_annualized_volatility_is_positive_for_variable_returns() -> None:
    result = annualized_volatility(
        [Decimal("100"), Decimal("102"), Decimal("101"), Decimal("105")]
    )

    assert result is not None
    assert result > 0


def test_maximum_drawdown_uses_peak_to_trough_loss() -> None:
    values = [Decimal("100"), Decimal("120"), Decimal("90"), Decimal("110")]

    assert maximum_drawdown(values) == Decimal("-0.25")


def test_maximum_drawdown_returns_zero_when_no_loss() -> None:
    values = [Decimal("100"), Decimal("110"), Decimal("120")]

    assert maximum_drawdown(values) == Decimal("0")


@pytest.mark.parametrize(
    ("metric", "value", "expected"),
    [
        ("largest_holding", Decimal("0.36"), "high"),
        ("largest_holding", Decimal("0.26"), "elevated"),
        ("largest_holding", Decimal("0.16"), "moderate"),
        ("largest_holding", Decimal("0.10"), "low"),
        ("top_three", Decimal("0.71"), "high"),
        ("top_three", Decimal("0.56"), "elevated"),
        ("volatility", Decimal("0.31"), "high"),
        ("volatility", Decimal("0.21"), "elevated"),
        ("drawdown", Decimal("-0.21"), "high"),
        ("drawdown", Decimal("-0.11"), "elevated"),
    ],
)
def test_risk_label_thresholds(metric: str, value: Decimal, expected: str) -> None:
    assert risk_label(metric, value) == expected


def test_overall_label_returns_highest_severity() -> None:
    assert overall_label(["low", "moderate", "elevated"]) == "elevated"
    assert overall_label(["unavailable"]) == "unavailable"


def test_build_portfolio_value_series_sums_ticker_values_by_date() -> None:
    series = build_portfolio_value_series(
        quantities={"AAPL": Decimal("2"), "MSFT": Decimal("3")},
        historical_prices={
            "AAPL": [(date(2026, 1, 1), Decimal("100")), (date(2026, 1, 2), Decimal("110"))],
            "MSFT": [(date(2026, 1, 1), Decimal("50")), (date(2026, 1, 2), Decimal("60"))],
        },
    )

    assert series == [
        (date(2026, 1, 1), Decimal("350")),
        (date(2026, 1, 2), Decimal("400")),
    ]
