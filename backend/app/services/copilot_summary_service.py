import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models import CopilotConversation, CopilotMessage
from app.services.ai import AICompletionRequest, AIProviderError, get_ai_provider
from app.services.ai.types import AIMessage

logger = get_logger(__name__)


class CopilotSummaryResponse(BaseModel):
    summary: str = Field(min_length=20, max_length=2400)

    model_config = ConfigDict(extra="forbid")


def _summary_schema() -> dict[str, Any]:
    return CopilotSummaryResponse.model_json_schema()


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

    raise ValueError("Copilot summary response did not contain a JSON object.")


def _parse_summary_response(content: str) -> CopilotSummaryResponse:
    try:
        payload = json.loads(_extract_json_object(content))
        return CopilotSummaryResponse.model_validate(payload)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ValueError(f"Copilot summary response was invalid: {exc}") from exc


def should_schedule_copilot_summary(
    db: Session,
    conversation: CopilotConversation,
    *,
    through_message_id: int,
) -> bool:
    settings = get_settings()
    last_summarized_id = conversation.last_summarized_message_id or 0
    if through_message_id <= last_summarized_id:
        return False

    unsummarized_count = db.scalar(
        select(func.count(CopilotMessage.id)).where(
            CopilotMessage.conversation_id == conversation.id,
            CopilotMessage.id > last_summarized_id,
            CopilotMessage.id <= through_message_id,
        )
    )
    return int(unsummarized_count or 0) >= settings.copilot_summary_trigger_message_count


def _build_summary_messages(
    *,
    existing_summary: str | None,
    messages: list[CopilotMessage],
) -> list[AIMessage]:
    prompt = {
        "task": "Summarize older SignalDesk Report Copilot conversation context for future answers.",
        "rules": [
            "Return exactly one JSON object matching the JSON Schema.",
            "Do not answer the user. Create durable memory for future turns.",
            "Preserve user concerns, clarified assumptions, already-covered answers, unresolved follow-ups, and missing-data notes.",
            "Keep the summary concise and factual.",
            "Do not add market facts beyond what appears in the conversation.",
        ],
        "json_schema": _summary_schema(),
        "existing_summary": existing_summary,
        "messages_to_summarize": [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at.isoformat() if message.created_at else None,
            }
            for message in messages
        ],
    }
    return [
        AIMessage(
            role="system",
            content=(
                "You compact Report Copilot conversations into durable memory. "
                "Return valid JSON only."
            ),
        ),
        AIMessage(role="user", content=json.dumps(prompt, default=str, separators=(",", ":"))),
    ]


def maybe_summarize_copilot_conversation(conversation_id: int, through_message_id: int) -> None:
    settings = get_settings()
    if not settings.openrouter_enabled or not settings.openrouter_api_key:
        logger.info(
            "Copilot summary skipped conversation_id=%s reason=openrouter_unavailable",
            conversation_id,
        )
        return

    with SessionLocal() as db:
        conversation = db.get(CopilotConversation, conversation_id)
        if conversation is None:
            logger.info("Copilot summary skipped conversation_id=%s reason=missing_conversation", conversation_id)
            return
        if not should_schedule_copilot_summary(db, conversation, through_message_id=through_message_id):
            return

        last_summarized_id = conversation.last_summarized_message_id or 0
        messages = list(
            db.scalars(
                select(CopilotMessage)
                .where(
                    CopilotMessage.conversation_id == conversation.id,
                    CopilotMessage.id > last_summarized_id,
                    CopilotMessage.id <= through_message_id,
                )
                .order_by(CopilotMessage.id.asc())
            ).all()
        )
        if not messages:
            return

        try:
            response = get_ai_provider().complete(
                AICompletionRequest(
                    model=settings.openrouter_copilot_summary_model,
                    messages=_build_summary_messages(
                        existing_summary=conversation.summary,
                        messages=messages,
                    ),
                    temperature=0,
                    max_tokens=settings.openrouter_copilot_summary_max_tokens,
                )
            )
            parsed = _parse_summary_response(response.content)
        except (AIProviderError, ValueError) as exc:
            logger.warning(
                "Copilot summary failed conversation_id=%s through_message_id=%s error=%s",
                conversation_id,
                through_message_id,
                exc,
            )
            return

        db.refresh(conversation)
        if (conversation.last_summarized_message_id or 0) >= through_message_id:
            logger.info(
                "Copilot summary skipped stale write conversation_id=%s through_message_id=%s",
                conversation_id,
                through_message_id,
            )
            return

        conversation.summary = parsed.summary
        conversation.last_summarized_message_id = through_message_id
        db.commit()
        logger.info(
            "Copilot summary updated conversation_id=%s through_message_id=%s model=%s",
            conversation_id,
            through_message_id,
            response.model,
        )
