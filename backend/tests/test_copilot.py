from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.db.session import Base, get_db
from app.main import app
from app.models import CopilotConversation, CopilotMessage, Portfolio, Report, User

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


def test_create_report_message_stores_user_and_phase_7a_placeholder() -> None:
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

    with TestingSessionLocal() as db:
        messages = (
            db.query(CopilotMessage)
            .filter(CopilotMessage.report_id == report_id)
            .order_by(CopilotMessage.id)
            .all()
        )
        assert [message.role for message in messages] == ["user", "assistant"]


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
