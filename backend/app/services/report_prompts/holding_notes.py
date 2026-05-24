from typing import Any

from app.services.ai.types import AIMessage
from app.services.report_prompts.common import prompt_messages
from app.services.report_prompts.context import normalized_report_context
from app.services.report_validator import ai_holding_notes_json_schema


def _holding_inputs_with_related_news(
    report_json: dict[str, Any],
    news_impact_explanations: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    compact_context = normalized_report_context(report_json)
    news_by_id = {
        item.get("news_id"): item
        for item in compact_context["news_items"]
        if item.get("news_id")
    }
    generated_news_by_id = {
        item.get("news_id"): item
        for item in news_impact_explanations
        if item.get("news_id")
    }
    holding_inputs = []
    for holding in compact_context["holding_analysis_inputs"]:
        related_news = []
        for news_id in holding.get("related_news_ids", []):
            source_item = news_by_id.get(news_id)
            generated_item = generated_news_by_id.get(news_id)
            if not source_item:
                continue
            related_news.append(
                {
                    "news_id": news_id,
                    "title": source_item.get("title"),
                    "provider_summary": source_item.get("provider_summary"),
                    "sentiment_label": source_item.get("sentiment_label"),
                    "portfolio_relevance_score": source_item.get("portfolio_relevance_score"),
                    "news_sentiment_exposure": source_item.get("news_sentiment_exposure"),
                    "negative_sentiment_exposure": source_item.get("negative_sentiment_exposure"),
                    "news_risk_score": source_item.get("news_risk_score"),
                    "portfolio_impact": generated_item.get("portfolio_impact") if generated_item else None,
                }
            )
        holding_inputs.append({**holding, "related_news": related_news})
    return holding_inputs


def build_holding_notes_messages(
    report_json: dict[str, Any],
    news_impact_explanations: list[dict[str, Any]],
) -> list[AIMessage]:
    user_prompt = {
        "task": "Generate only the Holding Notes AI section for a SignalDesk Risk Analysis Report.",
        "output_contract": {
            "instructions": [
                "Return exactly one JSON object matching the provided JSON Schema.",
                "Generate exactly one holding_note for every item in holding_analysis_inputs.",
                "Use each holding's financial position data, portfolio weight, unrealized P/L, recent return, sector, deterministic note, and related_news.",
                "Do not use unrelated ticker news. If related_news is empty, say the note is based on position/risk data only.",
                "The note should be 2-3 sentences and should explain what matters about this holding in this portfolio.",
                "bull_case, bear_case, key_risks, and monitoring_point must be specific to the ticker and the supplied evidence.",
                "evidence_used must include 'holding_stats' and any news_id values actually used.",
                "Frame bull_case and bear_case as evidence-based context, not predictions. Avoid phrases like upside potential, downside target, price should rise, or will drive returns.",
                "Do not invent numeric thresholds, target weights, benchmark comparisons, or tax/legal actions. If a useful threshold is not supplied, describe the metric to monitor without a cutoff.",
                "Do not provide buy/sell/hold advice.",
            ],
            "json_schema": ai_holding_notes_json_schema(),
        },
        "holding_analysis_inputs": _holding_inputs_with_related_news(report_json, news_impact_explanations),
    }
    return prompt_messages(user_prompt)
