from typing import Any

from app.services.ai.types import AIMessage
from app.services.report_prompts.common import prompt_messages
from app.services.report_prompts.context import normalized_report_context
from app.services.report_validator import ai_report_review_json_schema


def build_report_review_messages(
    report_json: dict[str, Any],
    ai_analysis: dict[str, Any],
) -> list[AIMessage]:
    compact_context = normalized_report_context(report_json)
    review_prompt = {
        "task": "Audit a generated SignalDesk AI risk report without rewriting it.",
        "instructions": [
            "Return exactly one JSON object matching the provided JSON Schema.",
            "Review the generated ai_analysis against the supplied deterministic report_context.",
            "Do not revise the report. Produce only confidence and audit findings.",
            "Reward source-grounded statements that match deterministic evidence.",
            "Flag unsupported claims, uncomputed thresholds, overstated smaller-holding impact, direct investment advice, tax/legal advice, and claims that go beyond the supplied context.",
            "Treat suggested questions as exploratory prompts; do not flag them only because they ask for future Copilot analysis.",
            "Use skeptical_points for statements that are directionally reasonable but should be interpreted cautiously.",
            "Use unsupported_or_weak_claims for claims that are not supported by the deterministic context or generated evidence.",
            "Use missing_context for unavailable evidence such as benchmarks, long-term history, correlations, or limited news windows.",
            "Confidence score should reflect how safe the report is to present as a monitoring readout, not whether the portfolio itself is low risk.",
            "Do not give investment advice.",
        ],
        "json_schema": ai_report_review_json_schema(),
        "report_context": {
            "portfolio": compact_context["portfolio"],
            "risk": compact_context["risk"],
            "news_fetch": compact_context["news_fetch"],
            "news_items": compact_context["news_items"],
            "holding_analysis_inputs": compact_context["holding_analysis_inputs"],
        },
        "generated_ai_analysis": ai_analysis,
    }
    return prompt_messages(review_prompt)
