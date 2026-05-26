from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.usage import UsageEvent


class UsageAction(StrEnum):
    REPORT_RUN = "report_run"
    COPILOT_MESSAGE = "copilot_message"
    MARKET_REFRESH = "market_refresh"


@dataclass(frozen=True)
class UsageLimitStatus:
    action_type: str
    allowed: bool
    limit: int | None
    used: int
    remaining: int | None
    reset_at: datetime


class UsageLimitExceeded(Exception):
    def __init__(self, status: UsageLimitStatus) -> None:
        self.status = status
        super().__init__(f"Daily usage limit reached for {status.action_type}.")


def get_usage_limit_status(
    db: Session,
    *,
    user_id: int,
    action_type: UsageAction | str,
    now: datetime | None = None,
    settings: Settings | None = None,
) -> UsageLimitStatus:
    settings = settings or get_settings()
    action_value = _normalize_action_type(action_type)
    limit = _get_daily_limit(settings, action_value)
    window_start, reset_at = _daily_window(now)
    used = _count_user_events(db, user_id=user_id, action_type=action_value, window_start=window_start, reset_at=reset_at)

    if limit is None:
        return UsageLimitStatus(
            action_type=action_value,
            allowed=True,
            limit=None,
            used=used,
            remaining=None,
            reset_at=reset_at,
        )

    remaining = max(limit - used, 0)
    return UsageLimitStatus(
        action_type=action_value,
        allowed=used < limit,
        limit=limit,
        used=used,
        remaining=remaining,
        reset_at=reset_at,
    )


def record_usage_event(
    db: Session,
    *,
    user_id: int,
    action_type: UsageAction | str,
    resource_type: str | None = None,
    resource_id: int | str | None = None,
    provider: str | None = None,
    model: str | None = None,
    metadata: dict[str, Any] | None = None,
    created_at: datetime | None = None,
) -> UsageEvent:
    event = UsageEvent(
        user_id=user_id,
        action_type=_normalize_action_type(action_type),
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        provider=provider,
        model=model,
        metadata_json=metadata,
    )
    if created_at is not None:
        event.created_at = created_at
    db.add(event)
    db.flush()
    return event


def enforce_usage_limit_and_record(
    db: Session,
    *,
    user_id: int,
    action_type: UsageAction | str,
    resource_type: str | None = None,
    resource_id: int | str | None = None,
    provider: str | None = None,
    model: str | None = None,
    metadata: dict[str, Any] | None = None,
    now: datetime | None = None,
    settings: Settings | None = None,
) -> tuple[UsageEvent, UsageLimitStatus]:
    status = get_usage_limit_status(
        db,
        user_id=user_id,
        action_type=action_type,
        now=now,
        settings=settings,
    )
    if not status.allowed:
        raise UsageLimitExceeded(status)

    event = record_usage_event(
        db,
        user_id=user_id,
        action_type=action_type,
        resource_type=resource_type,
        resource_id=resource_id,
        provider=provider,
        model=model,
        metadata=metadata,
        created_at=now,
    )
    updated_status = UsageLimitStatus(
        action_type=status.action_type,
        allowed=(status.used + 1) < status.limit if status.limit is not None else True,
        limit=status.limit,
        used=status.used + 1,
        remaining=max((status.remaining or 0) - 1, 0) if status.remaining is not None else None,
        reset_at=status.reset_at,
    )
    return event, updated_status


def _count_user_events(
    db: Session,
    *,
    user_id: int,
    action_type: str,
    window_start: datetime,
    reset_at: datetime,
) -> int:
    return int(
        db.scalar(
            select(func.count(UsageEvent.id)).where(
                UsageEvent.user_id == user_id,
                UsageEvent.action_type == action_type,
                UsageEvent.created_at >= window_start,
                UsageEvent.created_at < reset_at,
            )
        )
        or 0
    )


def _daily_window(now: datetime | None = None) -> tuple[datetime, datetime]:
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    current = current.astimezone(UTC)
    window_start = current.replace(hour=0, minute=0, second=0, microsecond=0)
    return window_start, window_start + timedelta(days=1)


def _get_daily_limit(settings: Settings, action_type: str) -> int | None:
    limits = {
        UsageAction.REPORT_RUN.value: settings.usage_limit_report_runs_per_user_per_day,
        UsageAction.COPILOT_MESSAGE.value: settings.usage_limit_copilot_messages_per_user_per_day,
        UsageAction.MARKET_REFRESH.value: settings.usage_limit_market_refreshes_per_user_per_day,
    }
    if action_type not in limits:
        raise ValueError(f"Unsupported usage action type: {action_type}")
    limit = limits[action_type]
    return limit if limit > 0 else None


def _normalize_action_type(action_type: UsageAction | str) -> str:
    return action_type.value if isinstance(action_type, UsageAction) else action_type
