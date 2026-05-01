from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_user
from app.api import dependencies
from app.db.session import Base, get_db
from app.main import app
from app.models import Holding, Portfolio, User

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
        user = db.query(User).filter(User.external_id == "user-a").one()
        yield user


client = TestClient(app)


def setup_function() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_current_user


def teardown_function() -> None:
    app.dependency_overrides.pop(get_current_user, None)


def _seed_two_users(db: Session) -> tuple[Holding, Holding]:
    user_a = User(external_id="user-a", email="a@example.com", display_name="User A")
    user_b = User(external_id="user-b", email="b@example.com", display_name="User B")
    db.add_all([user_a, user_b])
    db.flush()

    portfolio_a = Portfolio(user_id=user_a.id, name="User A Portfolio", base_currency="USD")
    portfolio_b = Portfolio(user_id=user_b.id, name="User B Portfolio", base_currency="USD")
    db.add_all([portfolio_a, portfolio_b])
    db.flush()

    holding_a = Holding(
        portfolio_id=portfolio_a.id,
        ticker="AAA",
        quantity=Decimal("1"),
        average_cost=Decimal("100"),
        mock_current_price=Decimal("110"),
    )
    holding_b = Holding(
        portfolio_id=portfolio_b.id,
        ticker="BBB",
        quantity=Decimal("1"),
        average_cost=Decimal("200"),
        mock_current_price=Decimal("210"),
    )
    db.add_all([holding_a, holding_b])
    db.commit()
    db.refresh(holding_a)
    db.refresh(holding_b)
    return holding_a, holding_b


def test_portfolio_endpoint_returns_current_users_portfolio_only() -> None:
    with TestingSessionLocal() as db:
        _seed_two_users(db)

    response = client.get("/api/portfolio")

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "User A Portfolio"
    assert [holding["ticker"] for holding in body["holdings"]] == ["AAA"]


def test_update_holding_does_not_cross_user_boundary() -> None:
    with TestingSessionLocal() as db:
        _, other_user_holding = _seed_two_users(db)

    response = client.patch(
        f"/api/holdings/{other_user_holding.id}",
        json={"quantity": 3},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Holding not found."


def test_bearer_token_maps_to_supabase_owned_portfolio(monkeypatch) -> None:
    app.dependency_overrides.pop(get_current_user, None)
    monkeypatch.setattr(
        dependencies,
        "verify_supabase_access_token",
        lambda token: {"sub": "auth-user", "email": "auth@example.com"},
    )

    with TestingSessionLocal() as db:
        user = User(
            external_id="supabase:auth-user",
            email="auth@example.com",
            display_name="Auth User",
        )
        other_user = User(
            external_id="supabase:other-user",
            email="other@example.com",
            display_name="Other User",
        )
        db.add_all([user, other_user])
        db.flush()

        portfolio = Portfolio(user_id=user.id, name="Authenticated Portfolio", base_currency="USD")
        other_portfolio = Portfolio(user_id=other_user.id, name="Other Portfolio", base_currency="USD")
        db.add_all([portfolio, other_portfolio])
        db.flush()
        db.add_all(
            [
                Holding(
                    portfolio_id=portfolio.id,
                    ticker="AUTH",
                    quantity=Decimal("2"),
                    average_cost=Decimal("50"),
                    mock_current_price=Decimal("55"),
                ),
                Holding(
                    portfolio_id=other_portfolio.id,
                    ticker="NOPE",
                    quantity=Decimal("2"),
                    average_cost=Decimal("50"),
                    mock_current_price=Decimal("55"),
                ),
            ]
        )
        db.commit()

    response = client.get("/api/portfolio", headers={"Authorization": "Bearer fake-token"})

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Authenticated Portfolio"
    assert [holding["ticker"] for holding in body["holdings"]] == ["AUTH"]
