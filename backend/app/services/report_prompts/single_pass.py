from typing import Any

from app.services.ai.types import AIMessage
from app.services.report_prompts.common import prompt_messages
from app.services.report_prompts.context import normalized_report_context
from app.services.report_validator import ai_report_json_schema


def build_report_generation_messages(report_json: dict[str, Any]) -> list[AIMessage]:
    compact_context = normalized_report_context(report_json)
    user_prompt = {
        "task": "Generate the AI analysis sections for a SignalDesk Risk Analysis Report.",
        "output_contract": {
            "instructions": [
                "Return exactly one JSON object matching the provided JSON Schema.",
                "Executive summary: summarize the whole report, not only the largest ticker or latest news. It may repeat key report findings. Cover portfolio construction/concentration, the main deterministic risk metrics such as volatility or drawdown when available, material news/sentiment themes, and important data limitations. Keep it 4-7 sentences.",
                "Executive summary key_takeaways: provide 3-5 bullets that together cover concentration/diversification, risk metrics, news/sentiment if material, and data limitations if present. Do not make all takeaways about one ticker unless the provided evidence truly contains nothing else material.",
                "Risk driver explanations: explain the mechanics behind each deterministic driver. Mention news only when news_items directly reinforces that driver, such as concentration risk in a ticker with high-risk or negative-sentiment news.",
                "Use report_context.news_items for news impact explanations. Do not summarize the article again. The provider summary is already shown in the UI. Write only portfolio_impact in 1-3 sentences and at most 100 words.",
                "Each portfolio_impact must explain why the news matters to this portfolio and include one sentence about sentiment/ranking using holding weight, ticker relevance, sentiment exposure, negative sentiment exposure, or news risk score when available.",
                "Preserve each source_url exactly when a URL is supplied.",
                "Use report_context.holding_analysis_inputs for holding notes. Combine financial position data, recent return, portfolio weight, and only the news referenced by related_news_ids.",
                "For holding notes, do not use unrelated ticker news. If related_news_ids is empty, say the note is based on position/risk data only.",
                "Holding notes must include distinct note, bull_case, bear_case, key_risks, monitoring_point, and evidence_used. evidence_used should include 'holding_stats' and any related news_id values actually used.",
                "Client briefing: write a client-ready readout in plain English that covers the overall portfolio, not just the dominant holding. Include the top financial/risk issue, relevant risk metrics such as volatility/drawdown when available, any material news/sentiment issue, what could change the risk picture, and the next monitoring priority.",
                "Do not force a news/sentiment issue if news_items are weak, neutral, stale, or not material; say news evidence is limited instead.",
                "Client briefing must not include suggested questions, numbered questions, or new facts. It may briefly restate key findings, but must add practical monitoring context rather than copying the executive summary.",
                "Suggested questions: generate only questions the user could ask next. They must be answerable from this report context and must not introduce new claims.",
                "Do not use identical or near-identical sentences across sections.",
            ],
            "json_schema": ai_report_json_schema(),
        },
        "report_context": compact_context,
    }
    return prompt_messages(user_prompt)
