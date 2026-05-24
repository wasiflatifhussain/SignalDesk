from app.services.ai.types import AIMessage
from app.services.report_prompts.common import prompt_messages
from app.services.report_prompts.context import normalized_report_context
from app.services.report_validator import ai_news_impact_json_schema


def build_news_impact_messages(report_json: dict) -> list[AIMessage]:
    compact_context = normalized_report_context(report_json)
    user_prompt = {
        "task": "Generate only the News Impact AI section for a SignalDesk Risk Analysis Report.",
        "output_contract": {
            "instructions": [
                "Return exactly one JSON object matching the provided JSON Schema.",
                "Use report_context.news_items only.",
                "Generate exactly one news_impact_explanation for every item in report_context.news_items.",
                "Preserve each news_id, ticker, title, and source_url exactly.",
                "Do not summarize the article again. The provider summary is already shown in the UI.",
                "portfolio_impact must be 1-2 sentences and at most 90 words.",
                "Explain why the article matters to this specific portfolio using holding weight, ticker relevance, sentiment exposure, negative sentiment exposure, or news risk score when available.",
                "Include one concise sentiment or monitoring-relevance implication inside portfolio_impact.",
                "If the article is weakly related or immaterial because the holding weight is tiny, say so plainly.",
                "Do not use phrases like ranking adjustment, ranking unchanged, investment priority, favorable ranking, or actionable positioning.",
                "Do not imply the article predicts future price direction. Say whether the evidence is positive, negative, mixed, or immaterial for monitoring this portfolio.",
            ],
            "json_schema": ai_news_impact_json_schema(),
        },
        "report_context": {
            "portfolio": compact_context["portfolio"],
            "news_items": compact_context["news_items"],
        },
    }
    return prompt_messages(user_prompt)
