from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models import CopilotConversation, CopilotMessage, Report
from app.services.ai import AICompletionRequest, AIProviderError, get_ai_provider
from app.services.copilot_context import compact_report_context
from app.services.copilot_prompt_builder import build_copilot_messages, build_copilot_repair_messages
from app.services.copilot_validator import CopilotAIResponse, CopilotValidationError, parse_copilot_response

logger = get_logger(__name__)


@dataclass(frozen=True)
class CopilotAnswer:
    content: str
    citations: list[dict[str, Any]]
    confidence: str
    needs_more_data: bool
    model: str | None
    token_count_input: int | None = None
    token_count_output: int | None = None
    error_message: str | None = None


def load_recent_copilot_messages(
    db: Session,
    conversation: CopilotConversation,
    *,
    exclude_message_id: int | None = None,
) -> list[CopilotMessage]:
    settings = get_settings()
    stmt = (
        select(CopilotMessage)
        .where(CopilotMessage.conversation_id == conversation.id)
        .order_by(CopilotMessage.created_at.desc(), CopilotMessage.id.desc())
        .limit(settings.copilot_recent_message_limit)
    )
    if exclude_message_id is not None:
        stmt = stmt.where(CopilotMessage.id != exclude_message_id)
    messages = list(db.scalars(stmt).all())
    messages.reverse()
    return messages


def _fallback_answer(reason: str) -> CopilotAnswer:
    return CopilotAnswer(
        content=(
            "I could not generate a grounded copilot answer right now. Your question was saved, "
            "but the AI answer service was unavailable. Please try again after checking the AI configuration."
        ),
        citations=[],
        confidence="low",
        needs_more_data=True,
        model=None,
        error_message=reason,
    )


def _public_copilot_failure_message(exc: Exception) -> str:
    if isinstance(exc, AIProviderError):
        labels = {
            "missing_api_key": "OpenRouter API key is not configured.",
            "request_failed": "AI answer service request failed. Please try again after checking the AI model configuration.",
            "invalid_response": "AI answer service returned an invalid response. Please try again.",
        }
        return labels.get(exc.code, "AI answer service was unavailable. Please try again.")
    if isinstance(exc, CopilotValidationError):
        return "AI answer service returned a response that could not be validated. Please try again."
    return "AI answer service was unavailable. Please try again."


def _usage_value(metadata: dict[str, Any], key: str) -> int | None:
    usage = metadata.get("usage")
    if not isinstance(usage, dict):
        return None
    value = usage.get(key)
    return int(value) if isinstance(value, int | float) else None


def _to_answer(parsed: CopilotAIResponse, *, model: str, metadata: dict[str, Any]) -> CopilotAnswer:
    return CopilotAnswer(
        content=parsed.answer,
        citations=[citation.model_dump(mode="json") for citation in parsed.citations],
        confidence=parsed.confidence,
        needs_more_data=parsed.needs_more_data,
        model=model,
        token_count_input=_usage_value(metadata, "prompt_tokens"),
        token_count_output=_usage_value(metadata, "completion_tokens"),
    )


def answer_copilot_question(
    db: Session,
    *,
    report: Report,
    conversation: CopilotConversation,
    current_user_message: CopilotMessage,
    mode: str = "thinking",
) -> CopilotAnswer:
    settings = get_settings()
    if not settings.openrouter_enabled:
        logger.warning("Copilot answer skipped report_id=%s reason=openrouter_disabled", report.id)
        return _fallback_answer("OpenRouter is disabled.")
    if not settings.openrouter_api_key:
        logger.warning("Copilot answer skipped report_id=%s reason=missing_openrouter_key", report.id)
        return _fallback_answer("OpenRouter API key is not configured.")
    if not report.report_json:
        logger.warning("Copilot answer skipped report_id=%s reason=missing_report_json", report.id)
        return _fallback_answer("Report JSON is unavailable.")

    report_context = compact_report_context(report.report_json)
    recent_messages = load_recent_copilot_messages(
        db,
        conversation,
        exclude_message_id=current_user_message.id,
    )
    provider = get_ai_provider()
    model = (
        settings.openrouter_copilot_instant_model
        if mode == "instant"
        else settings.openrouter_copilot_thinking_model
    )

    try:
        logger.info(
            "Copilot answer started report_id=%s conversation_id=%s mode=%s model=%s",
            report.id,
            conversation.id,
            mode,
            model,
        )
        response = provider.complete(
            AICompletionRequest(
                model=model,
                messages=build_copilot_messages(
                    report_context=report_context,
                    conversation_summary=conversation.summary,
                    recent_messages=recent_messages,
                    current_question=current_user_message.content,
                ),
                temperature=settings.openrouter_temperature,
                max_tokens=settings.openrouter_copilot_max_tokens,
            )
        )
        try:
            parsed = parse_copilot_response(response.content)
            logger.info("Copilot answer generated report_id=%s model=%s", report.id, response.model)
            return _to_answer(parsed, model=response.model, metadata=response.raw_metadata)
        except CopilotValidationError as validation_error:
            logger.warning(
                "Copilot answer validation failed; attempting repair report_id=%s model=%s error=%s",
                report.id,
                settings.openrouter_repair_model,
                validation_error,
            )
            repair_response = provider.complete(
                AICompletionRequest(
                    model=settings.openrouter_repair_model,
                    messages=build_copilot_repair_messages(
                        invalid_content=response.content,
                        validation_error=str(validation_error),
                        report_context=report_context,
                        current_question=current_user_message.content,
                    ),
                    temperature=0,
                    max_tokens=settings.openrouter_copilot_max_tokens,
                )
            )
            parsed = parse_copilot_response(repair_response.content)
            logger.info(
                "Copilot answer repair generated report_id=%s report_model=%s repair_model=%s",
                report.id,
                response.model,
                repair_response.model,
            )
            return _to_answer(parsed, model=repair_response.model, metadata=repair_response.raw_metadata)
    except (AIProviderError, CopilotValidationError) as exc:
        logger.warning("Copilot answer failed report_id=%s error=%s", report.id, exc)
        return _fallback_answer(_public_copilot_failure_message(exc))
