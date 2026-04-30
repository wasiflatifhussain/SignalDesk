from datetime import date

from pydantic import BaseModel

from app.services.risk_config import RiskLabel


class RiskMetric(BaseModel):
    value: float | None
    label: RiskLabel
    description: str


class SectorExposure(BaseModel):
    sector: str
    market_value: float
    weight: float


class HoldingRiskContribution(BaseModel):
    ticker: str
    market_value: float
    weight: float
    recent_return: float | None


class RiskSnapshotRead(BaseModel):
    portfolio_id: int
    as_of_date: date
    lookback_days: int
    overall_label: RiskLabel
    top_holding_concentration: RiskMetric
    top_three_concentration: RiskMetric
    annualized_volatility: RiskMetric
    maximum_drawdown: RiskMetric
    worst_recent_holding: HoldingRiskContribution | None
    sector_exposure: list[SectorExposure]
    holding_risk: list[HoldingRiskContribution]
    data_warnings: list[str]
