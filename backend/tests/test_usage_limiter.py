from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.db.session import Base
from app.models import UsageEvent, User
from app.services.usage_limiter import (
    UsageAction,
    UsageLimitExceeded,
    enforce_usage_limit_and_record,
    get_usage_limit_status,
    record_usage_event,
)

engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def setup_function() -> None:
    get_settings.cache_clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def teardown_function() -> None:
    get_settings.cache_clear()


def _seed_user(external_id: str = "usage-user") -> User:
    with TestingSessionLocal() as db:
        user = User(external_id=external_id, email=f"{external_id}@example.com", display_name="Usage User")
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def test_usage_limit_status_counts_only_same_user_action_and_day(monkeypatch) -> None:
    monkeypatch.setenv("USAGE_LIMIT_COPILOT_MESSAGES_PER_USER_PER_DAY", "2")
    get_settings.cache_clear()
    now = datetime(2026, 5, 26, 12, 0, tzinfo=UTC)
    user = _seed_user()
    other_user = _seed_user("other-usage-user")

    with TestingSessionLocal() as db:
        record_usage_event(
            db,
            user_id=user.id,
            action_type=UsageAction.COPILOT_MESSAGE,
            created_at=now - timedelta(hours=1),
        )
        record_usage_event(
            db,
            user_id=user.id,
            action_type=UsageAction.REPORT_RUN,
            created_at=now - timedelta(hours=1),
        )
        record_usage_event(
            db,
            user_id=other_user.id,
            action_type=UsageAction.COPILOT_MESSAGE,
            created_at=now - timedelta(hours=1),
        )
        record_usage_event(
            db,
            user_id=user.id,
            action_type=UsageAction.COPILOT_MESSAGE,
            created_at=now - timedelta(days=1),
        )
        db.commit()

        status = get_usage_limit_status(
            db,
            user_id=user.id,
            action_type=UsageAction.COPILOT_MESSAGE,
            now=now,
        )

    assert status.allowed is True
    assert status.limit == 2
    assert status.used == 1
    assert status.remaining == 1
    assert status.reset_at == datetime(2026, 5, 27, tzinfo=UTC)


def test_enforce_usage_limit_records_allowed_event_with_metadata(monkeypatch) -> None:
    monkeypatch.setenv("USAGE_LIMIT_REPORT_RUNS_PER_USER_PER_DAY", "2")
    get_settings.cache_clear()
    now = datetime(2026, 5, 26, 8, 15, tzinfo=UTC)
    user = _seed_user()

    with TestingSessionLocal() as db:
        event, status = enforce_usage_limit_and_record(
            db,
            user_id=user.id,
            action_type=UsageAction.REPORT_RUN,
            resource_type="report",
            resource_id=27,
            provider="openrouter",
            model="qwen/qwen3.6-plus",
            metadata={"mode": "demo"},
            now=now,
        )
        db.commit()

        saved_event = db.get(UsageEvent, event.id)

    assert status.used == 1
    assert status.remaining == 1
    assert saved_event is not None
    assert saved_event.user_id == user.id
    assert saved_event.action_type == "report_run"
    assert saved_event.resource_type == "report"
    assert saved_event.resource_id == "27"
    assert saved_event.provider == "openrouter"
    assert saved_event.model == "qwen/qwen3.6-plus"
    assert saved_event.metadata_json == {"mode": "demo"}


def test_enforce_usage_limit_blocks_when_daily_limit_is_reached(monkeypatch) -> None:
    monkeypatch.setenv("USAGE_LIMIT_MARKET_REFRESHES_PER_USER_PER_DAY", "1")
    get_settings.cache_clear()
    now = datetime(2026, 5, 26, 9, 30, tzinfo=UTC)
    user = _seed_user()

    with TestingSessionLocal() as db:
        enforce_usage_limit_and_record(
            db,
            user_id=user.id,
            action_type=UsageAction.MARKET_REFRESH,
            resource_type="ticker",
            resource_id="NVDA",
            now=now,
        )
        db.commit()

        with pytest.raises(UsageLimitExceeded) as exc_info:
            enforce_usage_limit_and_record(
                db,
                user_id=user.id,
                action_type=UsageAction.MARKET_REFRESH,
                resource_type="ticker",
                resource_id="NVDA",
                now=now + timedelta(minutes=1),
            )

        assert db.query(UsageEvent).count() == 1

    status = exc_info.value.status
    assert status.allowed is False
    assert status.limit == 1
    assert status.used == 1
    assert status.remaining == 0


def test_zero_or_negative_limit_disables_limit(monkeypatch) -> None:
    monkeypatch.setenv("USAGE_LIMIT_COPILOT_MESSAGES_PER_USER_PER_DAY", "0")
    get_settings.cache_clear()
    now = datetime(2026, 5, 26, 10, 0, tzinfo=UTC)
    user = _seed_user()

    with TestingSessionLocal() as db:
        for index in range(3):
            enforce_usage_limit_and_record(
                db,
                user_id=user.id,
                action_type=UsageAction.COPILOT_MESSAGE,
                resource_type="report",
                resource_id=index,
                now=now + timedelta(minutes=index),
            )
        status = get_usage_limit_status(
            db,
            user_id=user.id,
            action_type=UsageAction.COPILOT_MESSAGE,
            now=now,
        )

    assert status.allowed is True
    assert status.limit is None
    assert status.used == 3
    assert status.remaining is None
