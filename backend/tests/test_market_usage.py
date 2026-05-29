from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.db.session import Base, get_db
from app.main import app
from app.models import Holding, MarketQuote, Portfolio, UsageEvent, User
from app.services import market_data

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
        user = db.query(User).filter(User.external_id == "market-user").one()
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


def _seed_market_portfolio(db: Session) -> tuple[User, Portfolio]:
    user = User(external_id="market-user", email="market@example.com", display_name="Market User")
    db.add(user)
    db.flush()
    portfolio = Portfolio(user_id=user.id, name="Market Portfolio", base_currency="USD")
    db.add(portfolio)
    db.flush()
    db.add_all(
        [
            Holding(
                portfolio_id=portfolio.id,
                ticker="AAA",
                quantity=Decimal("2"),
                average_cost=Decimal("90"),
                mock_current_price=Decimal("100"),
            ),
            MarketQuote(
                ticker="AAA",
                current_price=Decimal("100"),
                previous_close=Decimal("99"),
                fetched_at=datetime.now(timezone.utc),
            ),
        ]
    )
    db.commit()
    db.refresh(user)
    db.refresh(portfolio)
    return user, portfolio


def test_market_refresh_records_usage_event(monkeypatch) -> None:
    monkeypatch.setattr(market_data, "get_quote_with_stale_fallback", lambda db, ticker: (None, None))
    monkeypatch.setattr(market_data, "get_or_refresh_company_profile", lambda db, ticker: None)
    with TestingSessionLocal() as db:
        user, portfolio = _seed_market_portfolio(db)

    response = client.post("/api/market/refresh")

    assert response.status_code == 200
    with TestingSessionLocal() as db:
        usage_event = db.query(UsageEvent).filter(UsageEvent.action_type == "market_refresh").one()
        assert usage_event.user_id == user.id
        assert usage_event.resource_type == "portfolio"
        assert usage_event.resource_id == str(portfolio.id)
        assert usage_event.provider == "alpha_vantage"
        assert usage_event.metadata_json == {"holdings": 1, "errors": 0}


def test_market_refresh_returns_429_when_daily_user_limit_reached(monkeypatch) -> None:
    refresh_calls = 0

    def fake_quote(db, ticker):
        nonlocal refresh_calls
        refresh_calls += 1
        return None, None

    monkeypatch.setenv("USAGE_LIMIT_MARKET_REFRESHES_PER_USER_PER_DAY", "1")
    get_settings.cache_clear()
    monkeypatch.setattr(market_data, "get_quote_with_stale_fallback", fake_quote)
    with TestingSessionLocal() as db:
        user, portfolio = _seed_market_portfolio(db)
        db.add(
            UsageEvent(
                user_id=user.id,
                action_type="market_refresh",
                resource_type="portfolio",
                resource_id=str(portfolio.id),
                created_at=datetime.now(UTC) - timedelta(minutes=10),
            )
        )
        db.commit()

    response = client.post("/api/market/refresh")

    assert response.status_code == 429
    detail = response.json()["detail"]
    assert detail["code"] == "usage_limit_reached"
    assert detail["action_type"] == "market_refresh"
    assert detail["scope"] == "user"
    assert detail["remaining"] == 0
    assert refresh_calls == 0


def test_market_refresh_uses_cooldown_without_provider_call_or_usage_event(monkeypatch) -> None:
    refresh_calls = 0

    def fake_quote(db, ticker):
        nonlocal refresh_calls
        refresh_calls += 1
        return None, None

    monkeypatch.setenv("USAGE_MARKET_REFRESH_COOLDOWN_SECONDS", "120")
    get_settings.cache_clear()
    monkeypatch.setattr(market_data, "get_quote_with_stale_fallback", fake_quote)
    with TestingSessionLocal() as db:
        user, portfolio = _seed_market_portfolio(db)
        db.add(
            UsageEvent(
                user_id=user.id,
                action_type="market_refresh",
                resource_type="portfolio",
                resource_id=str(portfolio.id),
                created_at=datetime.now(UTC),
            )
        )
        db.commit()

    response = client.post("/api/market/refresh")

    assert response.status_code == 200
    body = response.json()
    assert "refreshed recently" in body["market_data_message"]
    assert refresh_calls == 0
    with TestingSessionLocal() as db:
        assert db.query(UsageEvent).filter(UsageEvent.action_type == "market_refresh").count() == 1


def test_ticker_refresh_uses_cooldown_without_provider_call_or_usage_event(monkeypatch) -> None:
    refresh_calls = 0

    def fake_quote(db, ticker):
        nonlocal refresh_calls
        refresh_calls += 1
        return None, None

    monkeypatch.setenv("USAGE_MARKET_REFRESH_COOLDOWN_SECONDS", "120")
    get_settings.cache_clear()
    monkeypatch.setattr(market_data, "get_quote_with_stale_fallback", fake_quote)
    with TestingSessionLocal() as db:
        user, _ = _seed_market_portfolio(db)
        db.add(
            UsageEvent(
                user_id=user.id,
                action_type="market_refresh",
                resource_type="ticker",
                resource_id="AAA",
                created_at=datetime.now(UTC),
            )
        )
        db.commit()

    response = client.post("/api/market/refresh/AAA")

    assert response.status_code == 200
    body = response.json()
    assert "refreshed recently" in body["market_data_message"]
    assert refresh_calls == 0
    with TestingSessionLocal() as db:
        assert db.query(UsageEvent).filter(UsageEvent.action_type == "market_refresh").count() == 1
