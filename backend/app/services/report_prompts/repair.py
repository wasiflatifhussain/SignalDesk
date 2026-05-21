from typing import Any

from app.services.ai.types import AIMessage
from app.services.report_prompts.common import prompt_messages
from app.services.report_prompts.context import normalized_report_context
from app.services.report_validator import ai_report_json_schema


def build_report_repair_messages(
    *,
    invalid_content: str,
    validation_error: str,
    report_json: dict[str, Any],
) -> list[AIMessage]:
    repair_prompt = {
        "task": "Repair the invalid AI report response into valid JSON.",
        "rules": [
            "Return valid JSON only.",
            "Do not add new facts beyond the supplied report context.",
            "Conform exactly to the JSON Schema.",
            "If a field cannot be supported, use cautious wording or data limitations.",
        ],
        "validation_error": validation_error,
        "json_schema": ai_report_json_schema(),
        "report_context": normalized_report_context(report_json),
        "invalid_response": invalid_content[:12000],
    }
    return prompt_messages(repair_prompt)


def build_stage_repair_messages(
    *,
    stage: str,
    invalid_content: str,
    validation_error: str,
    json_schema: dict[str, Any],
    report_context: dict[str, Any],
) -> list[AIMessage]:
    repair_prompt = {
        "task": f"Repair the invalid {stage} AI response into valid JSON.",
        "rules": [
            "Return valid JSON only.",
            "Do not add new facts beyond the supplied report context.",
            "Conform exactly to the JSON Schema.",
            "If a field cannot be supported, use cautious wording or data limitations.",
        ],
        "validation_error": validation_error,
        "json_schema": json_schema,
        "report_context": report_context,
        "invalid_response": invalid_content[:12000],
    }
    return prompt_messages(repair_prompt)
