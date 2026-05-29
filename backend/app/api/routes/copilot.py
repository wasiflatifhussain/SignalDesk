from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import get_db
from app.models import CopilotConversation, CopilotMessage, Portfolio, Report, User
from app.schemas import CopilotMessageCreate, CopilotMessagesRead, CopilotSendMessageRead
from app.services.copilot_service import answer_copilot_question
from app.services.copilot_summary_service import (
    maybe_summarize_copilot_conversation,
    should_schedule_copilot_summary,
)
from app.services.usage_limiter import (
    UsageAction,
    UsageLimitExceeded,
    ensure_usage_allowed,
    record_usage_event,
    usage_limit_error_detail,
)

router = APIRouter(prefix="/api/reports/{report_id}/messages", tags=["report-copilot"])
logger = get_logger(__name__)


def _get_owned_report(db: Session, report_id: int, user: User) -> Report:
    report = db.scalar(
        select(Report)
        .join(Portfolio, Report.portfolio_id == Portfolio.id)
        .where(Report.id == report_id, Portfolio.user_id == user.id)
    )
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return report


def _get_or_create_conversation(db: Session, report: Report) -> CopilotConversation:
    conversation = db.scalar(
        select(CopilotConversation).where(CopilotConversation.report_id == report.id)
    )
    if conversation is not None:
        return conversation

    conversation = CopilotConversation(report_id=report.id)
    db.add(conversation)
    db.flush()
    return conversation


@router.get("", response_model=CopilotMessagesRead)
def list_report_messages(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    report = _get_owned_report(db, report_id, current_user)
    conversation = _get_or_create_conversation(db, report)
    messages = db.scalars(
        select(CopilotMessage)
        .where(CopilotMessage.conversation_id == conversation.id)
        .order_by(CopilotMessage.created_at.asc(), CopilotMessage.id.asc())
    ).all()
    db.commit()
    db.refresh(conversation)
    logger.info(
        "Copilot messages listed user_id=%s report_id=%s count=%s",
        current_user.id,
        report.id,
        len(messages),
    )
    return {"conversation": conversation, "messages": messages}


@router.post("", response_model=CopilotSendMessageRead, status_code=status.HTTP_201_CREATED)
def create_report_message(
    report_id: int,
    payload: CopilotMessageCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    settings = get_settings()
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Message cannot be empty.")
    if len(message) > settings.copilot_max_message_length:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Message cannot exceed {settings.copilot_max_message_length} characters.",
        )

    report = _get_owned_report(db, report_id, current_user)
    try:
        ensure_usage_allowed(db, user_id=current_user.id, action_type=UsageAction.COPILOT_MESSAGE)
    except UsageLimitExceeded as exc:
        logger.info(
            "Copilot message rejected user_id=%s report_id=%s reason=usage_limit scope=%s used=%s limit=%s",
            current_user.id,
            report.id,
            exc.status.scope,
            exc.status.used,
            exc.status.limit,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=usage_limit_error_detail(exc.status),
        ) from exc

    conversation = _get_or_create_conversation(db, report)
    user_message = CopilotMessage(
        report_id=report.id,
        conversation_id=conversation.id,
        role="user",
        content=message,
    )
    db.add(user_message)
    db.flush()
    db.commit()
    db.refresh(conversation)
    db.refresh(user_message)

    answer = answer_copilot_question(
        db,
        report=report,
        conversation=conversation,
        current_user_message=user_message,
        mode=payload.mode,
    )
    assistant_message = CopilotMessage(
        report_id=report.id,
        conversation_id=conversation.id,
        role="assistant",
        content=answer.content,
        citations_json=answer.citations,
        confidence=answer.confidence,
        needs_more_data=answer.needs_more_data,
        model=answer.model,
        token_count_input=answer.token_count_input,
        token_count_output=answer.token_count_output,
        error_message=answer.error_message,
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(conversation)
    db.refresh(user_message)
    db.refresh(assistant_message)
    record_usage_event(
        db,
        user_id=current_user.id,
        action_type=UsageAction.COPILOT_MESSAGE,
        resource_type="report",
        resource_id=report.id,
        provider="openrouter",
        model=assistant_message.model,
        metadata={
            "mode": payload.mode,
            "confidence": assistant_message.confidence,
            "needs_more_data": assistant_message.needs_more_data,
            "error": bool(assistant_message.error_message),
        },
    )
    db.commit()
    if should_schedule_copilot_summary(db, conversation, through_message_id=assistant_message.id):
        background_tasks.add_task(
            maybe_summarize_copilot_conversation,
            conversation.id,
            assistant_message.id,
        )
    logger.info(
        "Copilot message stored user_id=%s report_id=%s conversation_id=%s user_message_id=%s assistant_message_id=%s",
        current_user.id,
        report.id,
        conversation.id,
        user_message.id,
        assistant_message.id,
    )
    return {
        "conversation": conversation,
        "user_message": user_message,
        "assistant_message": assistant_message,
    }
