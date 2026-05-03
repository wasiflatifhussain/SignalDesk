from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


ReportStatus = Literal["pending", "running", "completed", "failed"]


class ReportSourceRead(BaseModel):
    id: int
    source_type: str
    ticker: str | None
    title: str | None
    url: str | None
    provider: str
    published_at: datetime | None
    metadata_json: dict[str, Any] | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReportRead(BaseModel):
    id: int
    portfolio_id: int
    status: ReportStatus
    generated_at: datetime | None
    market_data_provider: str
    ai_provider: str | None
    ai_model: str | None
    report_json: dict[str, Any] | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    sources: list[ReportSourceRead] = []

    model_config = ConfigDict(from_attributes=True)


class ReportRunRead(BaseModel):
    report_id: int
    status: ReportStatus


class ReportListItemRead(BaseModel):
    id: int
    portfolio_id: int
    portfolio_name: str
    status: ReportStatus
    generated_at: datetime | None
    created_at: datetime
    updated_at: datetime
    market_data_provider: str
    ai_provider: str | None
    ai_model: str | None
    overall_risk_label: str | None = None
    portfolio_value: float | None = None
    news_count: int = 0
    error_message: str | None
