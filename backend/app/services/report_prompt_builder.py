import json
from typing import Any

from app.services.ai.types import AIMessage
from app.services.report_validator import ai_report_json_schema


SYSTEM_PROMPT = """You are SignalDesk's portfolio risk analyst.

You write concise, source-grounded portfolio risk briefings for an authenticated user.
Your job is to explain the deterministic evidence provided by the backend. You must not invent
prices, forecasts, ratings, recommendations, citations, or market events that are not present in
the provided JSON.

Rules:
- Use only the supplied report context as evidence.
- Do not give buy/sell/hold advice or personalized investment instructions.
- Explain deterministic metrics; do not recalculate them or override their labels.
- Treat news sentiment fields as already computed evidence.
- When news sentiment evidence exists, connect ticker sentiment, relevance, holding weight,
  sentiment exposure, negative sentiment exposure, and news risk score to portfolio impact.
- If evidence is missing or limited, say that plainly in data_limitations or the relevant note.
- Avoid repetition across sections. Each section must do a different job.
- Return valid JSON only. Do not wrap the JSON in Markdown.
"""


def _compact_report_context(report_json: dict[str, Any]) -> dict[str, Any]:
    risk = report_json.get("risk", {})
    portfolio = report_json.get("portfolio", {})
    news_impacts = report_json.get("news_impacts", [])
    holding_notes = report_json.get("holding_notes", [])

    return {
        "schema_version": report_json.get("schema_version"),
        "generated_at": report_json.get("generated_at"),
        "portfolio": {
            "base_currency": portfolio.get("base_currency"),
            "summary": portfolio.get("summary"),
        },
        "risk": {
            "overall_label": risk.get("overall_label"),
            "drivers": risk.get("drivers", [])[:6],
            "sector_exposure": risk.get("sector_exposure", [])[:10],
            "data_warnings": risk.get("data_warnings", []),
        },
        "news_fetch": report_json.get("news_fetch", {}),
        "news_impacts": news_impacts[:15],
        "holding_notes": holding_notes[:12],
    }


def build_report_generation_messages(report_json: dict[str, Any]) -> list[AIMessage]:
    output_schema = ai_report_json_schema()
    compact_context = _compact_report_context(report_json)
    user_prompt = {
        "task": "Generate the AI analysis sections for a SignalDesk Risk Analysis Report.",
        "output_contract": {
            "instructions": [
                "Return exactly one JSON object matching the provided JSON Schema.",
                "Executive summary: concise top-level interpretation of the report.",
                "Risk driver explanations: explain the mechanics behind each deterministic driver.",
                "News impact explanations: first summarize what the article says in article_summary, then explain portfolio-specific impact in portfolio_impact. Preserve each source_url exactly when a URL is supplied.",
                "Holding notes: provide ticker-specific notes with distinct bull case, bear case, and key risks.",
                "Client briefing: write a client-ready readout in plain English. Focus on what to monitor next, what could change the risk picture, and where data is limited. Do not restate the executive summary or repeat risk driver descriptions.",
                "Suggested questions must be answerable from this report context.",
                "Do not use identical or near-identical sentences across sections.",
            ],
            "json_schema": output_schema,
        },
        "report_context": compact_context,
    }
    return [
        AIMessage(role="system", content=SYSTEM_PROMPT),
        AIMessage(role="user", content=json.dumps(user_prompt, default=str, separators=(",", ":"))),
    ]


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
        "report_context": _compact_report_context(report_json),
        "invalid_response": invalid_content[:12000],
    }
    return [
        AIMessage(role="system", content=SYSTEM_PROMPT),
        AIMessage(role="user", content=json.dumps(repair_prompt, default=str, separators=(",", ":"))),
    ]
