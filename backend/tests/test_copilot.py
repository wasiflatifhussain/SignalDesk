from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.db.session import Base, get_db
from app.main import app
from app.models import CopilotConversation, CopilotMessage, Portfolio, Report, UsageEvent, User

engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def override_get_db():
    with TestingSessionLocal() as db:
        yield db


def override_current_user():
    with TestingSessionLocal() as db:
        user = db.query(User).filter(User.external_id == "copilot-user").one()
        yield user


client = TestClient(app)


def setup_function() -> None:
    get_settings.cache_clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_current_user


def teardown_function() -> None:
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)
    get_settings.cache_clear()


def _seed_report(db: Session) -> tuple[User, Report]:
    user = User(external_id="copilot-user", email="copilot@example.com", display_name="Copilot User")
    db.add(user)
    db.flush()
    portfolio = Portfolio(user_id=user.id, name="Copilot Portfolio", base_currency="USD")
    db.add(portfolio)
    db.flush()
    report = Report(
        portfolio_id=portfolio.id,
        status="completed",
        report_json={
            "portfolio": {"id": portfolio.id},
            "risk": {"overall_label": "high"},
            "suggested_questions": ["What is driving risk?"],
        },
    )
    db.add(report)
    db.commit()
    db.refresh(user)
    db.refresh(report)
    return user, report


def test_list_report_messages_creates_empty_conversation() -> None:
    with TestingSessionLocal() as db:
        _, report = _seed_report(db)
        report_id = report.id

    response = client.get(f"/api/reports/{report_id}/messages")

    assert response.status_code == 200
    body = response.json()
    assert body["conversation"]["report_id"] == report_id
    assert body["messages"] == []

    with TestingSessionLocal() as db:
        conversation_count = db.query(CopilotConversation).count()
        assert conversation_count == 1


def test_create_report_message_stores_user_and_fallback_assistant(monkeypatch) -> None:
    monkeypatch.setenv("OPENROUTER_ENABLED", "false")
    get_settings.cache_clear()
    with TestingSessionLocal() as db:
        _, report = _seed_report(db)
        report_id = report.id

    response = client.post(
        f"/api/reports/{report_id}/messages",
        json={"message": "Why is this report high risk?"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["conversation"]["report_id"] == report_id
    assert body["user_message"]["role"] == "user"
    assert body["user_message"]["content"] == "Why is this report high risk?"
    assert body["assistant_message"]["role"] == "assistant"
    assert body["assistant_message"]["confidence"] == "low"
    assert body["assistant_message"]["needs_more_data"] is True
    assert body["assistant_message"]["error_message"] == "OpenRouter is disabled."

    with TestingSessionLocal() as db:
        messages = (
            db.query(CopilotMessage)
            .filter(CopilotMessage.report_id == report_id)
            .order_by(CopilotMessage.id)
            .all()
        )
        assert [message.role for message in messages] == ["user", "assistant"]
        usage_event = db.query(UsageEvent).filter(UsageEvent.action_type == "copilot_message").one()
        assert usage_event.user_id == 1
        assert usage_event.resource_type == "report"
        assert usage_event.resource_id == str(report_id)
        assert usage_event.metadata_json == {
            "mode": "thinking",
            "confidence": "low",
            "needs_more_data": True,
            "error": True,
        }


def test_create_report_message_sanitizes_provider_failure(monkeypatch) -> None:
    from app.services import copilot_service
    from app.services.ai import AIProviderError

    class FailingProvider:
        name = "openrouter"

        def complete(self, request):
            raise AIProviderError(
                "OpenRouter request failed with status 400: user_id=user_secret",
                code="request_failed",
            )

    monkeypatch.setenv("OPENROUTER_ENABLED", "true")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    get_settings.cache_clear()
    monkeypatch.setattr(copilot_service, "get_ai_provider", lambda: FailingProvider())
    with TestingSessionLocal() as db:
        _, report = _seed_report(db)
        report_id = report.id

    response = client.post(
        f"/api/reports/{report_id}/messages",
        json={"message": "Why is this report high risk?"},
    )

    assert response.status_code == 201
    body = response.json()
    error_message = body["assistant_message"]["error_message"]
    assert error_message == "AI answer service request failed. Please try again after checking the AI model configuration."
    assert "user_secret" not in error_message


def test_create_report_message_returns_429_when_daily_user_limit_reached(monkeypatch) -> None:
    monkeypatch.setenv("COPILOT_MAX_MESSAGE_LENGTH", "4000")
    monkeypatch.setenv("COPILOT_SUMMARY_TRIGGER_MESSAGE_COUNT", "100")
    monkeypatch.setenv("USAGE_LIMIT_COPILOT_MESSAGES_PER_USER_PER_DAY", "1")
    monkeypatch.setenv("OPENROUTER_ENABLED", "false")
    get_settings.cache_clear()
    with TestingSessionLocal() as db:
        _, report = _seed_report(db)
        db.add(
            UsageEvent(
                user_id=1,
                action_type="copilot_message",
                resource_type="report",
                resource_id=str(report.id),
                created_at=datetime.now(UTC),
            )
        )
        db.commit()
        report_id = report.id

    response = client.post(
        f"/api/reports/{report_id}/messages",
        json={"message": "Why is this high risk?"},
    )

    assert response.status_code == 429
    detail = response.json()["detail"]
    assert detail["code"] == "usage_limit_reached"
    assert detail["action_type"] == "copilot_message"
    assert detail["scope"] == "user"
    assert detail["remaining"] == 0

    with TestingSessionLocal() as db:
        assert db.query(CopilotMessage).count() == 0


def test_copilot_messages_deny_cross_user_report_access() -> None:
    with TestingSessionLocal() as db:
        _seed_report(db)
        other_user = User(
            external_id="other-copilot-user",
            email="other@example.com",
            display_name="Other User",
        )
        db.add(other_user)
        db.flush()
        other_portfolio = Portfolio(user_id=other_user.id, name="Other Portfolio", base_currency="USD")
        db.add(other_portfolio)
        db.flush()
        other_report = Report(
            portfolio_id=other_portfolio.id,
            status="completed",
            report_json={"portfolio": {"id": other_portfolio.id}},
        )
        db.add(other_report)
        db.commit()
        db.refresh(other_report)
        other_report_id = other_report.id

    get_response = client.get(f"/api/reports/{other_report_id}/messages")
    post_response = client.post(
        f"/api/reports/{other_report_id}/messages",
        json={"message": "Can I see this?"},
    )

    assert get_response.status_code == 404
    assert post_response.status_code == 404


def test_create_report_message_respects_configured_length_limit(monkeypatch) -> None:
    monkeypatch.setenv("COPILOT_MAX_MESSAGE_LENGTH", "8")
    get_settings.cache_clear()
    with TestingSessionLocal() as db:
        _, report = _seed_report(db)
        report_id = report.id

    response = client.post(
        f"/api/reports/{report_id}/messages",
        json={"message": "too long for configured limit"},
    )

    assert response.status_code == 413


def test_create_report_message_stores_grounded_ai_answer(monkeypatch) -> None:
    from app.services import copilot_service
    from app.services.ai.types import AICompletionResponse

    class FakeProvider:
        name = "openrouter"

        def complete(self, request):
            return AICompletionResponse(
                content="""
                {
                  "answer": "The report marks this portfolio high risk because the supplied risk section says overall risk is high.",
                  "citations": [
                    {
                      "type": "report_section",
                      "label": "Risk Drivers",
                      "section_id": "risk_drivers",
                      "url": null
                    }
                  ],
                  "confidence": "high",
                  "needs_more_data": false
                }
                """,
                model=request.model,
                provider="openrouter",
                raw_metadata={"usage": {"prompt_tokens": 10, "completion_tokens": 20}},
            )

    monkeypatch.setenv("OPENROUTER_ENABLED", "true")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    get_settings.cache_clear()
    monkeypatch.setattr(copilot_service, "get_ai_provider", lambda: FakeProvider())
    with TestingSessionLocal() as db:
        _, report = _seed_report(db)
        report_id = report.id

    response = client.post(
        f"/api/reports/{report_id}/messages",
        json={"message": "Why is this report high risk?"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["assistant_message"]["confidence"] == "high"
    assert body["assistant_message"]["needs_more_data"] is False
    assert body["assistant_message"]["model"] == "qwen/qwen3.6-plus"
    assert body["assistant_message"]["citations_json"][0]["section_id"] == "risk_drivers"
    assert body["assistant_message"]["error_message"] is None


def test_create_report_message_uses_instant_copilot_model(monkeypatch) -> None:
    from app.services import copilot_service
    from app.services.ai.types import AICompletionResponse

    requested_models: list[str] = []

    class FakeProvider:
        name = "openrouter"

        def complete(self, request):
            requested_models.append(request.model)
            return AICompletionResponse(
                content="""
                {
                  "answer": "Instant mode uses the configured faster copilot model.",
                  "citations": [],
                  "confidence": "medium",
                  "needs_more_data": false
                }
                """,
                model=request.model,
                provider="openrouter",
                raw_metadata={"usage": {"prompt_tokens": 10, "completion_tokens": 20}},
            )

    monkeypatch.setenv("OPENROUTER_ENABLED", "true")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("OPENROUTER_COPILOT_INSTANT_MODEL", "qwen/qwen3.6-flash")
    monkeypatch.setenv("OPENROUTER_COPILOT_THINKING_MODEL", "qwen/qwen3.6-plus")
    get_settings.cache_clear()
    monkeypatch.setattr(copilot_service, "get_ai_provider", lambda: FakeProvider())
    with TestingSessionLocal() as db:
        _, report = _seed_report(db)
        report_id = report.id

    response = client.post(
        f"/api/reports/{report_id}/messages",
        json={"message": "Give me the quick version.", "mode": "instant"},
    )

    assert response.status_code == 201
    body = response.json()
    assert requested_models == ["qwen/qwen3.6-flash"]
    assert body["assistant_message"]["model"] == "qwen/qwen3.6-flash"


def test_create_report_message_rejects_unknown_copilot_mode() -> None:
    with TestingSessionLocal() as db:
        _, report = _seed_report(db)
        report_id = report.id

    response = client.post(
        f"/api/reports/{report_id}/messages",
        json={"message": "Try an unknown mode.", "mode": "turbo"},
    )

    assert response.status_code == 422


def test_create_report_message_schedules_summary_after_threshold(monkeypatch) -> None:
    from app.services import copilot_service, copilot_summary_service
    from app.services.ai.types import AICompletionResponse

    class FakeProvider:
        name = "openrouter"

        def complete(self, request):
            if request.model == "summary-model":
                return AICompletionResponse(
                    content='{"summary":"User asked about concentration risk and wants concise follow-up context."}',
                    model=request.model,
                    provider="openrouter",
                    raw_metadata={"usage": {"prompt_tokens": 8, "completion_tokens": 12}},
                )
            return AICompletionResponse(
                content="""
                {
                  "answer": "The report says overall risk is high, mostly due to concentration.",
                  "citations": [],
                  "confidence": "high",
                  "needs_more_data": false
                }
                """,
                model=request.model,
                provider="openrouter",
                raw_metadata={"usage": {"prompt_tokens": 10, "completion_tokens": 20}},
            )

    monkeypatch.setenv("OPENROUTER_ENABLED", "true")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("COPILOT_SUMMARY_TRIGGER_MESSAGE_COUNT", "4")
    monkeypatch.setenv("OPENROUTER_COPILOT_SUMMARY_MODEL", "summary-model")
    get_settings.cache_clear()
    monkeypatch.setattr(copilot_service, "get_ai_provider", lambda: FakeProvider())
    monkeypatch.setattr(copilot_summary_service, "get_ai_provider", lambda: FakeProvider())
    monkeypatch.setattr(copilot_summary_service, "SessionLocal", TestingSessionLocal)

    with TestingSessionLocal() as db:
        _, report = _seed_report(db)
        conversation = CopilotConversation(report_id=report.id)
        db.add(conversation)
        db.flush()
        db.add_all(
            [
                CopilotMessage(
                    report_id=report.id,
                    conversation_id=conversation.id,
                    role="user",
                    content="Old question",
                ),
                CopilotMessage(
                    report_id=report.id,
                    conversation_id=conversation.id,
                    role="assistant",
                    content="Old answer",
                    confidence="high",
                    needs_more_data=False,
                ),
            ]
        )
        db.commit()
        report_id = report.id
        conversation_id = conversation.id

    response = client.post(
        f"/api/reports/{report_id}/messages",
        json={"message": "What is the main risk?"},
    )

    assert response.status_code == 201
    with TestingSessionLocal() as db:
        conversation = db.get(CopilotConversation, conversation_id)
        assert conversation is not None
        assert conversation.summary == "User asked about concentration risk and wants concise follow-up context."
        assert conversation.last_summarized_message_id == response.json()["assistant_message"]["id"]


def test_copilot_summary_skips_stale_background_write(monkeypatch) -> None:
    from app.services import copilot_summary_service
    from app.services.ai.types import AICompletionResponse

    class FakeProvider:
        name = "openrouter"

        def complete(self, request):
            return AICompletionResponse(
                content='{"summary":"This stale summary should not be written."}',
                model=request.model,
                provider="openrouter",
                raw_metadata={},
            )

    monkeypatch.setenv("OPENROUTER_ENABLED", "true")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("COPILOT_SUMMARY_TRIGGER_MESSAGE_COUNT", "1")
    get_settings.cache_clear()
    monkeypatch.setattr(copilot_summary_service, "get_ai_provider", lambda: FakeProvider())
    monkeypatch.setattr(copilot_summary_service, "SessionLocal", TestingSessionLocal)

    with TestingSessionLocal() as db:
        _, report = _seed_report(db)
        conversation = CopilotConversation(
            report_id=report.id,
            summary="Newer summary already exists.",
            last_summarized_message_id=20,
        )
        db.add(conversation)
        db.flush()
        db.add(
            CopilotMessage(
                id=10,
                report_id=report.id,
                conversation_id=conversation.id,
                role="user",
                content="Earlier question",
            )
        )
        db.commit()
        conversation_id = conversation.id

    copilot_summary_service.maybe_summarize_copilot_conversation(conversation_id, 10)

    with TestingSessionLocal() as db:
        conversation = db.get(CopilotConversation, conversation_id)
        assert conversation is not None
        assert conversation.summary == "Newer summary already exists."
        assert conversation.last_summarized_message_id == 20
