from typing import Any

from app.services.ai.types import AIMessage
from app.services.report_prompts.common import prompt_messages
from app.services.report_prompts.context import normalized_report_context
from app.services.report_validator import ai_synthesis_json_schema


def build_report_synthesis_messages(
    report_json: dict[str, Any],
    news_impact_explanations: list[dict[str, Any]],
    holding_notes: list[dict[str, Any]],
) -> list[AIMessage]:
    compact_context = normalized_report_context(report_json)
    user_prompt = {
        "task": "Generate only the report-level synthesis sections for a SignalDesk Risk Analysis Report.",
        "output_contract": {
            "instructions": [
                "Return exactly one JSON object matching the provided JSON Schema.",
                "Do not generate news impact rows or holding notes in this stage.",
                "Executive summary: summarize the whole report. It may repeat key report findings. Cover portfolio construction/concentration, risk metrics such as volatility and drawdown when available, material news/sentiment themes, holding-level themes, and data limitations. Keep it 5-8 sentences.",
                "If one holding dominates portfolio-level risk, say that clearly, then include one separate sentence about notable smaller-holding themes from generated_holding_notes or generated_news_impact_explanations. Make clear those smaller-holding themes are monitoring context, not major portfolio-level risk drivers.",
                "Executive summary key_takeaways: provide 3-5 bullets that together cover concentration/diversification, risk metrics, news/sentiment if material, smaller-holding monitoring context when available, and data limitations if present.",
                "Risk driver explanations: explain the mechanics behind each deterministic driver. Mention generated news or holding-note evidence only when it directly reinforces that risk driver.",
                "Client briefing: write a client-ready monitoring readout in plain English that covers the overall portfolio, not just the dominant holding. Include the top risk issue, relevant volatility/drawdown metrics, material news/sentiment themes, evidence-based scenarios or metrics to monitor, and the next monitoring priority.",
                "Client briefing must stay analytical and scenario-oriented. Do not tell the user to rebalance, add assets, remove assets, harvest losses, or take portfolio actions.",
                "Separate portfolio-level drivers from holding-level monitoring themes. Portfolio-level drivers are metrics or holdings large enough to move total portfolio risk; holding-level themes are useful context for smaller positions but should not be overstated as portfolio-moving.",
                "If one holding dominates the portfolio, explain that dominance, then still briefly address whether the smaller holdings add meaningful diversification or separate news/sentiment themes.",
                "Do not introduce numeric thresholds, target weights, benchmark comparisons, or risk inflection points unless those exact values are supplied in report_context.",
                "Avoid predictive claims such as a metric will determine returns, will trigger volatility expansion, or will shift the portfolio risk label. Use monitoring language instead.",
                "Suggested questions: generate only questions the user could ask next. They must be answerable from this report context and must not introduce new claims.",
                "Do not use identical or near-identical sentences across sections.",
                "Do not give buy/sell/hold advice.",
            ],
            "json_schema": ai_synthesis_json_schema(),
        },
        "report_context": {
            "portfolio": compact_context["portfolio"],
            "risk": compact_context["risk"],
            "news_fetch": compact_context["news_fetch"],
            "generated_news_impact_explanations": news_impact_explanations,
            "generated_holding_notes": holding_notes,
        },
    }
    return prompt_messages(user_prompt)
