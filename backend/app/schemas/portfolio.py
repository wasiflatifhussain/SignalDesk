from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class HoldingBase(BaseModel):
    ticker: str = Field(min_length=1, max_length=12)
    quantity: float = Field(gt=0)
    average_cost: float = Field(gt=0)

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        return value.strip().upper()


class HoldingCreate(HoldingBase):
    pass


class HoldingUpdate(BaseModel):
    quantity: float | None = Field(default=None, gt=0)
    average_cost: float | None = Field(default=None, gt=0)


class HoldingRead(BaseModel):
    id: int
    ticker: str
    company_name: str | None
    sector: str | None
    quantity: float
    average_cost: float
    mock_current_price: float
    current_price: float
    price_source: str
    previous_close: float | None
    day_change_pct: float | None
    price_updated_at: datetime | None
    market_value: float
    unrealized_pl: float
    unrealized_pl_pct: float
    weight: float
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PortfolioSummary(BaseModel):
    total_value: float
    total_unrealized_pl: float
    total_unrealized_pl_pct: float
    holdings_count: int
    largest_holding_ticker: str | None
    largest_holding_weight: float


class PortfolioRead(BaseModel):
    id: int
    name: str
    base_currency: str
    summary: PortfolioSummary
    holdings: list[HoldingRead]
    market_data_message: str | None = None

    model_config = ConfigDict(from_attributes=True)
