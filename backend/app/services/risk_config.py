from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

RiskLabel = Literal["low", "moderate", "elevated", "high", "unavailable"]
RiskDirection = Literal["higher_is_riskier", "lower_is_riskier"]
RiskMetricKey = Literal["largest_holding", "top_three", "volatility", "drawdown"]

SEVERITY: dict[RiskLabel, int] = {
    "unavailable": -1,
    "low": 0,
    "moderate": 1,
    "elevated": 2,
    "high": 3,
}


@dataclass(frozen=True)
class RiskThresholdConfig:
    direction: RiskDirection
    thresholds: tuple[tuple[Decimal, RiskLabel], ...]


RISK_THRESHOLDS: dict[RiskMetricKey, RiskThresholdConfig] = {
    "largest_holding": RiskThresholdConfig(
        direction="higher_is_riskier",
        thresholds=(
            (Decimal("0.35"), "high"),
            (Decimal("0.25"), "elevated"),
            (Decimal("0.15"), "moderate"),
        ),
    ),
    "top_three": RiskThresholdConfig(
        direction="higher_is_riskier",
        thresholds=(
            (Decimal("0.70"), "high"),
            (Decimal("0.55"), "elevated"),
            (Decimal("0.40"), "moderate"),
        ),
    ),
    "volatility": RiskThresholdConfig(
        direction="higher_is_riskier",
        thresholds=(
            (Decimal("0.30"), "high"),
            (Decimal("0.20"), "elevated"),
            (Decimal("0.12"), "moderate"),
        ),
    ),
    "drawdown": RiskThresholdConfig(
        direction="lower_is_riskier",
        thresholds=(
            (Decimal("-0.20"), "high"),
            (Decimal("-0.10"), "elevated"),
            (Decimal("-0.05"), "moderate"),
        ),
    ),
}

METRIC_DESCRIPTIONS: dict[RiskMetricKey, str] = {
    "largest_holding": "Weight of the largest position in the portfolio.",
    "top_three": "Combined weight of the three largest positions.",
    "volatility": "Annualized volatility estimated from recent stored price history.",
    "drawdown": "Worst peak-to-trough portfolio decline over the measured window.",
}
