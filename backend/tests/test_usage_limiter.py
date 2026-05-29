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
    ensure_usage_allowed,
    get_usage_limit_status,
    latest_usage_event,
    record_usage_event,
    seconds_until_usage_cooldown_reset,
    usage_limit_error_detail,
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


def test_global_ai_limit_blocks_report_and_copilot_actions(monkeypatch) -> None:
    monkeypatch.setenv("USAGE_LIMIT_GLOBAL_AI_ACTIONS_PER_DAY", "1")
    monkeypatch.setenv("USAGE_LIMIT_REPORT_RUNS_PER_USER_PER_DAY", "10")
    get_settings.cache_clear()
    now = datetime(2026, 5, 26, 11, 0, tzinfo=UTC)
    user = _seed_user()

    with TestingSessionLocal() as db:
        record_usage_event(
            db,
            user_id=user.id,
            action_type=UsageAction.REPORT_RUN,
            created_at=now - timedelta(minutes=5),
        )
        db.commit()

        with pytest.raises(UsageLimitExceeded) as exc_info:
            ensure_usage_allowed(
                db,
                user_id=user.id,
                action_type=UsageAction.COPILOT_MESSAGE,
                now=now,
            )

    status = exc_info.value.status
    assert status.scope == "global_ai"
    assert status.action_type == "copilot_message"
    assert status.limit == 1
    assert status.used == 1


def test_usage_limit_error_detail_is_frontend_friendly(monkeypatch) -> None:
    monkeypatch.setenv("USAGE_LIMIT_REPORT_RUNS_PER_USER_PER_DAY", "1")
    get_settings.cache_clear()
    now = datetime(2026, 5, 26, 12, 0, tzinfo=UTC)
    user = _seed_user()

    with TestingSessionLocal() as db:
        record_usage_event(
            db,
            user_id=user.id,
            action_type=UsageAction.REPORT_RUN,
            created_at=now,
        )
        db.commit()

        with pytest.raises(UsageLimitExceeded) as exc_info:
            ensure_usage_allowed(
                db,
                user_id=user.id,
                action_type=UsageAction.REPORT_RUN,
                now=now,
            )

    detail = usage_limit_error_detail(exc_info.value.status)
    assert detail["code"] == "usage_limit_reached"
    assert detail["message"] == "Daily report generation limit reached. Try again after the daily reset."
    assert detail["action_type"] == "report_run"
    assert detail["scope"] == "user"
    assert detail["remaining"] == 0
    assert detail["reset_at"] == "2026-05-27T00:00:00+00:00"


def test_latest_usage_event_and_cooldown_remaining() -> None:
    now = datetime(2026, 5, 26, 12, 0, tzinfo=UTC)
    user = _seed_user()

    with TestingSessionLocal() as db:
        old_event = record_usage_event(
            db,
            user_id=user.id,
            action_type=UsageAction.MARKET_REFRESH,
            resource_type="ticker",
            resource_id="NVDA",
            created_at=now - timedelta(minutes=10),
        )
        latest_event = record_usage_event(
            db,
            user_id=user.id,
            action_type=UsageAction.MARKET_REFRESH,
            resource_type="ticker",
            resource_id="NVDA",
            created_at=now - timedelta(seconds=30),
        )
        old_event_id = old_event.id
        latest_event_id = latest_event.id
        db.commit()

        found_event = latest_usage_event(
            db,
            user_id=user.id,
            action_type=UsageAction.MARKET_REFRESH,
            resource_type="ticker",
            resource_id="NVDA",
        )

    assert found_event is not None
    assert found_event.id == latest_event_id
    assert found_event.id != old_event_id
    assert seconds_until_usage_cooldown_reset(found_event, cooldown_seconds=120, now=now) == 90
