import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


RiskPosture = Literal["low", "moderate", "elevated", "high", "unavailable"]
SeverityLabel = Literal["low", "moderate", "elevated", "high", "unavailable"]


class AIExecutiveSummary(BaseModel):
    summary: str = Field(min_length=20, max_length=1600)
    key_takeaways: list[str] = Field(min_length=2, max_length=5)
    risk_posture: RiskPosture
    data_limitations: list[str] = Field(default_factory=list, max_length=5)

    model_config = ConfigDict(extra="forbid")


class AIRiskDriverExplanation(BaseModel):
    driver_key: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=160)
    severity: SeverityLabel
    explanation: str = Field(min_length=20, max_length=1200)
    supporting_evidence: list[str] = Field(default_factory=list, max_length=5)

    model_config = ConfigDict(extra="forbid")


class AINewsImpactExplanation(BaseModel):
    ticker: str = Field(min_length=1, max_length=12)
    title: str = Field(min_length=1, max_length=500)
    source_url: str | None = Field(default=None, max_length=2000)
    portfolio_impact: str = Field(min_length=20, max_length=800)
    evidence_metrics: list[str] = Field(default_factory=list, max_length=5)

    model_config = ConfigDict(extra="forbid")


class AIHoldingNote(BaseModel):
    ticker: str = Field(min_length=1, max_length=12)
    note: str = Field(min_length=20, max_length=1000)
    bull_case: str = Field(min_length=10, max_length=800)
    bear_case: str = Field(min_length=10, max_length=800)
    key_risks: list[str] = Field(default_factory=list, max_length=4)
    monitoring_point: str = Field(min_length=10, max_length=600)
    evidence_used: list[str] = Field(default_factory=list, max_length=8)

    model_config = ConfigDict(extra="forbid")


class AIReportAnalysis(BaseModel):
    executive_summary: AIExecutiveSummary
    risk_driver_explanations: list[AIRiskDriverExplanation] = Field(min_length=1, max_length=6)
    news_impact_explanations: list[AINewsImpactExplanation] = Field(default_factory=list, max_length=15)
    holding_notes: list[AIHoldingNote] = Field(default_factory=list, max_length=12)
    client_briefing: str = Field(min_length=20, max_length=2400)
    suggested_questions: list[str] = Field(min_length=2, max_length=6)

    model_config = ConfigDict(extra="forbid")


class ReportValidationError(ValueError):
    pass


def ai_report_json_schema() -> dict:
    return AIReportAnalysis.model_json_schema()


def _extract_json_object(content: str) -> str:
    stripped = content.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        return stripped

    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", stripped, flags=re.DOTALL)
    if fenced:
        return fenced.group(1)

    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end != -1 and end > start:
        return stripped[start : end + 1]

    raise ReportValidationError("AI response did not contain a JSON object.")


def parse_ai_report_analysis(content: str) -> AIReportAnalysis:
    try:
        payload = json.loads(_extract_json_object(content))
    except json.JSONDecodeError as exc:
        raise ReportValidationError(f"AI response was not valid JSON: {exc}") from exc

    try:
        return AIReportAnalysis.model_validate(payload)
    except ValidationError as exc:
        raise ReportValidationError(f"AI response failed schema validation: {exc}") from exc
