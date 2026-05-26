import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


CopilotConfidence = Literal["low", "medium", "high"]


class CopilotCitation(BaseModel):
    type: Literal["report_section", "source"]
    label: str = Field(min_length=1, max_length=160)
    section_id: str | None = Field(default=None, max_length=120)
    url: str | None = Field(default=None, max_length=2000)

    model_config = ConfigDict(extra="forbid")


class CopilotAIResponse(BaseModel):
    answer: str = Field(min_length=20, max_length=2400)
    citations: list[CopilotCitation] = Field(default_factory=list, max_length=8)
    confidence: CopilotConfidence
    needs_more_data: bool

    model_config = ConfigDict(extra="forbid")


class CopilotValidationError(ValueError):
    pass


def copilot_response_json_schema() -> dict:
    return CopilotAIResponse.model_json_schema()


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

    raise CopilotValidationError("Copilot response did not contain a JSON object.")


def parse_copilot_response(content: str) -> CopilotAIResponse:
    try:
        payload = json.loads(_extract_json_object(content))
    except json.JSONDecodeError as exc:
        raise CopilotValidationError(f"Copilot response was not valid JSON: {exc}") from exc

    try:
        return CopilotAIResponse.model_validate(payload)
    except ValidationError as exc:
        raise CopilotValidationError(f"Copilot response failed schema validation: {exc}") from exc
