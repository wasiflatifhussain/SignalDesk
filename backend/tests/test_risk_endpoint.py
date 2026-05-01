from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_user
from app.db.session import Base, get_db
from app.main import app
from app.models import CompanyProfile, HistoricalPrice, Holding, MarketQuote, Portfolio
from app.services import market_data
from app.services.users import get_or_create_demo_user


engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def override_get_db():
    with TestingSessionLocal() as db:
        yield db


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def setup_function() -> None:
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides.pop(get_current_user, None)


def _seed_portfolio(db: Session) -> None:
    user = get_or_create_demo_user(db)
    portfolio = Portfolio(user_id=user.id, name="Risk Test", base_currency="USD")
    db.add(portfolio)
    db.flush()

    db.add_all(
        [
            Holding(
                portfolio_id=portfolio.id,
                ticker="AAA",
                quantity=Decimal("10"),
                average_cost=Decimal("90"),
                mock_current_price=Decimal("100"),
            ),
            Holding(
                portfolio_id=portfolio.id,
                ticker="BBB",
                quantity=Decimal("5"),
                average_cost=Decimal("45"),
                mock_current_price=Decimal("50"),
            ),
            MarketQuote(
                ticker="AAA",
                current_price=Decimal("100"),
                previous_close=Decimal("99"),
                fetched_at=datetime.now(timezone.utc),
            ),
            MarketQuote(
                ticker="BBB",
                current_price=Decimal("50"),
                previous_close=Decimal("51"),
                fetched_at=datetime.now(timezone.utc),
            ),
            CompanyProfile(ticker="AAA", sector="Technology", fetched_at=datetime.now(timezone.utc)),
            CompanyProfile(ticker="BBB", sector="Financial Services", fetched_at=datetime.now(timezone.utc)),
        ]
    )

    start_date = date.today() - timedelta(days=3)
    for ticker, prices in {
        "AAA": [Decimal("90"), Decimal("95"), Decimal("100")],
        "BBB": [Decimal("60"), Decimal("55"), Decimal("50")],
    }.items():
        for offset, price in enumerate(prices):
            db.add(
                HistoricalPrice(
                    ticker=ticker,
                    date=start_date + timedelta(days=offset),
                    close=price,
                    adjusted_close=price,
                    fetched_at=datetime.now(timezone.utc),
                )
            )
    db.commit()


def test_risk_snapshot_endpoint_returns_deterministic_metrics(monkeypatch) -> None:
    monkeypatch.setattr(market_data, "get_or_refresh_historical_prices", lambda db, ticker: 3)
    with TestingSessionLocal() as db:
        _seed_portfolio(db)

    response = client.get("/api/portfolio/risk-snapshot")

    assert response.status_code == 200
    body = response.json()
    assert body["portfolio_id"] == 1
    assert body["top_holding_concentration"]["value"] == 0.8
    assert body["top_holding_concentration"]["label"] == "high"
    assert body["top_three_concentration"]["value"] == 1.0
    assert body["sector_exposure"][0]["sector"] == "Technology"
    assert body["worst_recent_holding"]["ticker"] == "BBB"
    assert body["data_warnings"] == []


def test_risk_snapshot_endpoint_reports_limited_history(monkeypatch) -> None:
    monkeypatch.setattr(market_data, "get_or_refresh_historical_prices", lambda db, ticker: 0)
    with TestingSessionLocal() as db:
        user = get_or_create_demo_user(db)
        portfolio = Portfolio(user_id=user.id, name="Sparse", base_currency="USD")
        db.add(portfolio)
        db.flush()
        db.add(
            Holding(
                portfolio_id=portfolio.id,
                ticker="AAA",
                quantity=Decimal("1"),
                average_cost=Decimal("100"),
                mock_current_price=Decimal("100"),
            )
        )
        db.commit()

    response = client.get("/api/portfolio/risk-snapshot")

    assert response.status_code == 200
    body = response.json()
    assert body["annualized_volatility"]["label"] == "unavailable"
    assert "AAA has limited price history for risk calculations." in body["data_warnings"]
