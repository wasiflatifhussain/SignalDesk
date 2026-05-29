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
    scope: str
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
            scope="user",
            allowed=True,
            limit=None,
            used=used,
            remaining=None,
            reset_at=reset_at,
        )

    remaining = max(limit - used, 0)
    return UsageLimitStatus(
        action_type=action_value,
        scope="user",
        allowed=used < limit,
        limit=limit,
        used=used,
        remaining=remaining,
        reset_at=reset_at,
    )


def ensure_usage_allowed(
    db: Session,
    *,
    user_id: int,
    action_type: UsageAction | str,
    now: datetime | None = None,
    settings: Settings | None = None,
) -> UsageLimitStatus:
    settings = settings or get_settings()
    action_value = _normalize_action_type(action_type)
    user_status = get_usage_limit_status(
        db,
        user_id=user_id,
        action_type=action_value,
        now=now,
        settings=settings,
    )
    if not user_status.allowed:
        raise UsageLimitExceeded(user_status)

    global_ai_status = _get_global_limit_status(
        db,
        action_type=action_value,
        scope="global_ai",
        limit=settings.usage_limit_global_ai_actions_per_day,
        counted_actions={UsageAction.REPORT_RUN.value, UsageAction.COPILOT_MESSAGE.value},
        now=now,
    )
    if not global_ai_status.allowed:
        raise UsageLimitExceeded(global_ai_status)

    global_expensive_status = _get_global_limit_status(
        db,
        action_type=action_value,
        scope="global_expensive",
        limit=settings.usage_limit_global_expensive_actions_per_day,
        counted_actions={action.value for action in UsageAction},
        now=now,
    )
    if not global_expensive_status.allowed:
        raise UsageLimitExceeded(global_expensive_status)

    return user_status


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
    status = ensure_usage_allowed(
        db,
        user_id=user_id,
        action_type=action_type,
        now=now,
        settings=settings,
    )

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
        scope=status.scope,
        allowed=(status.used + 1) < status.limit if status.limit is not None else True,
        limit=status.limit,
        used=status.used + 1,
        remaining=max((status.remaining or 0) - 1, 0) if status.remaining is not None else None,
        reset_at=status.reset_at,
    )
    return event, updated_status


def usage_limit_error_detail(status: UsageLimitStatus) -> dict[str, Any]:
    return {
        "code": "usage_limit_reached",
        "message": _limit_message(status),
        "action_type": status.action_type,
        "scope": status.scope,
        "limit": status.limit,
        "used": status.used,
        "remaining": status.remaining,
        "reset_at": status.reset_at.isoformat(),
    }


def latest_usage_event(
    db: Session,
    *,
    user_id: int,
    action_type: UsageAction | str,
    resource_type: str | None = None,
    resource_id: int | str | None = None,
) -> UsageEvent | None:
    action_value = _normalize_action_type(action_type)
    conditions = [
        UsageEvent.user_id == user_id,
        UsageEvent.action_type == action_value,
    ]
    if resource_type is not None:
        conditions.append(UsageEvent.resource_type == resource_type)
    if resource_id is not None:
        conditions.append(UsageEvent.resource_id == str(resource_id))

    return db.scalar(
        select(UsageEvent)
        .where(*conditions)
        .order_by(UsageEvent.created_at.desc(), UsageEvent.id.desc())
        .limit(1)
    )


def seconds_until_usage_cooldown_reset(
    event: UsageEvent | None,
    *,
    cooldown_seconds: int,
    now: datetime | None = None,
) -> int:
    if event is None or cooldown_seconds <= 0 or event.created_at is None:
        return 0

    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    created_at = event.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)

    elapsed_seconds = (current.astimezone(UTC) - created_at.astimezone(UTC)).total_seconds()
    return max(cooldown_seconds - int(elapsed_seconds), 0)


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


def _get_global_limit_status(
    db: Session,
    *,
    action_type: str,
    scope: str,
    limit: int,
    counted_actions: set[str],
    now: datetime | None = None,
) -> UsageLimitStatus:
    window_start, reset_at = _daily_window(now)
    if action_type not in counted_actions or limit <= 0:
        return UsageLimitStatus(
            action_type=action_type,
            scope=scope,
            allowed=True,
            limit=None,
            used=_count_global_events(db, counted_actions=counted_actions, window_start=window_start, reset_at=reset_at),
            remaining=None,
            reset_at=reset_at,
        )

    used = _count_global_events(db, counted_actions=counted_actions, window_start=window_start, reset_at=reset_at)
    remaining = max(limit - used, 0)
    return UsageLimitStatus(
        action_type=action_type,
        scope=scope,
        allowed=used < limit,
        limit=limit,
        used=used,
        remaining=remaining,
        reset_at=reset_at,
    )


def _count_global_events(
    db: Session,
    *,
    counted_actions: set[str],
    window_start: datetime,
    reset_at: datetime,
) -> int:
    return int(
        db.scalar(
            select(func.count(UsageEvent.id)).where(
                UsageEvent.action_type.in_(counted_actions),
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


def _limit_message(status: UsageLimitStatus) -> str:
    action_labels = {
        UsageAction.REPORT_RUN.value: "report generation",
        UsageAction.COPILOT_MESSAGE.value: "copilot questions",
        UsageAction.MARKET_REFRESH.value: "market refreshes",
    }
    action_label = action_labels.get(status.action_type, status.action_type.replace("_", " "))
    if status.scope == "user":
        return f"Daily {action_label} limit reached. Try again after the daily reset."
    return "Daily demo usage limit reached. Try again after the daily reset."
