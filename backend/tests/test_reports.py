from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.db.session import Base, get_db
from app.main import app
from app.models import Holding, MarketQuote, NewsArticle, NewsArticleTicker, Portfolio, Report, UsageEvent, User
from app.services import news_fetcher
from app.services.news_ranker import rank_news
from app.services.report_validator import parse_ai_report_analysis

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
        user = db.query(User).filter(User.external_id == "report-user").one()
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


def _seed_user_portfolio(db: Session) -> tuple[User, Portfolio]:
    user = User(external_id="report-user", email="report@example.com", display_name="Report User")
    db.add(user)
    db.flush()
    portfolio = Portfolio(user_id=user.id, name="Report Portfolio", base_currency="USD")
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


def test_run_report_creates_completed_report(monkeypatch) -> None:
    monkeypatch.setenv("OPENROUTER_ENABLED", "false")
    get_settings.cache_clear()
    with TestingSessionLocal() as db:
        _, portfolio = _seed_user_portfolio(db)

    response = client.post("/api/reports/run")

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "completed"

    with TestingSessionLocal() as db:
        report = db.get(Report, body["report_id"])
        assert report is not None
        assert report.portfolio_id == portfolio.id
        assert report.report_json is not None
        assert report.report_json["portfolio"]["name"] == "Report Portfolio"
        assert report.report_json["risk"]["drivers"]
        assert report.report_json["news_fetch"]["strategy"] == "db_cached_per_top_weighted_ticker"
        assert report.report_json["news_fetch"]["requested_tickers"] == ["AAA"]
        assert report.report_json["schema_version"] == "phase_6a_ai_report_v1"
        assert report.report_json["ai_metadata"]["status"] == "fallback"
        assert report.report_json["ai_analysis"]["executive_summary"]["risk_posture"] in {
            "low",
            "moderate",
            "elevated",
            "high",
            "unavailable",
        }
        usage_event = db.query(UsageEvent).filter(UsageEvent.action_type == "report_run").one()
        portfolio = db.get(Portfolio, report.portfolio_id)
        assert portfolio is not None
        assert usage_event.user_id == portfolio.user_id
        assert usage_event.resource_type == "report"
        assert usage_event.resource_id == str(report.id)


def test_run_report_stores_sanitized_failure_message(monkeypatch) -> None:
    from app.services import report_generator

    def fail_context(*args, **kwargs):
        raise RuntimeError("raw provider failure user_id=user_secret")

    monkeypatch.setattr(report_generator, "build_report_context", fail_context)
    with TestingSessionLocal() as db:
        _seed_user_portfolio(db)

    response = client.post("/api/reports/run")

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "failed"

    with TestingSessionLocal() as db:
        report = db.get(Report, body["report_id"])
        assert report is not None
        assert report.error_message is not None
        assert "Report generation failed before completion" in report.error_message
        assert "user_secret" not in report.error_message


def test_run_report_returns_429_when_daily_user_limit_reached(monkeypatch) -> None:
    monkeypatch.setenv("OPENROUTER_ENABLED", "false")
    monkeypatch.setenv("USAGE_LIMIT_REPORT_RUNS_PER_USER_PER_DAY", "0")
    get_settings.cache_clear()
    with TestingSessionLocal() as db:
        _seed_user_portfolio(db)

    response = client.post("/api/reports/run")

    assert response.status_code == 201

    monkeypatch.setenv("USAGE_LIMIT_REPORT_RUNS_PER_USER_PER_DAY", "1")
    get_settings.cache_clear()
    response = client.post("/api/reports/run")

    assert response.status_code == 429
    detail = response.json()["detail"]
    assert detail["code"] == "usage_limit_reached"
    assert detail["action_type"] == "report_run"
    assert detail["scope"] == "user"
    assert detail["remaining"] == 0


def test_read_report_denies_cross_user_access() -> None:
    with TestingSessionLocal() as db:
        _, portfolio = _seed_user_portfolio(db)
        other_user = User(
            external_id="other-report-user",
            email="other@example.com",
            display_name="Other User",
        )
        db.add(other_user)
        db.flush()
        other_portfolio = Portfolio(
            user_id=other_user.id,
            name="Other Portfolio",
            base_currency="USD",
        )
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
        own_report = Report(
            portfolio_id=portfolio.id,
            status="completed",
            report_json={"portfolio": {"id": portfolio.id}},
        )
        db.add(own_report)
        db.commit()
        db.refresh(own_report)
        other_report_id = other_report.id
        own_report_id = own_report.id

    own_response = client.get(f"/api/reports/{own_report_id}")
    other_response = client.get(f"/api/reports/{other_report_id}")

    assert own_response.status_code == 200
    assert other_response.status_code == 404


def test_list_reports_returns_only_current_user_reports() -> None:
    with TestingSessionLocal() as db:
        _, portfolio = _seed_user_portfolio(db)
        other_user = User(
            external_id="other-report-user",
            email="other@example.com",
            display_name="Other User",
        )
        db.add(other_user)
        db.flush()
        other_portfolio = Portfolio(
            user_id=other_user.id,
            name="Other Portfolio",
            base_currency="USD",
        )
        db.add(other_portfolio)
        db.flush()
        db.add_all(
            [
                Report(
                    portfolio_id=portfolio.id,
                    status="completed",
                    report_json={
                        "portfolio": {
                            "summary": {"total_value": 2500},
                        },
                        "risk": {"overall_label": "low"},
                        "news_impacts": [{"title": "one"}, {"title": "two"}],
                    },
                ),
                Report(
                    portfolio_id=other_portfolio.id,
                    status="completed",
                    report_json={
                        "portfolio": {
                            "summary": {"total_value": 9999},
                        },
                        "risk": {"overall_label": "high"},
                        "news_impacts": [],
                    },
                ),
            ]
        )
        db.commit()

    response = client.get("/api/reports")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["portfolio_name"] == "Report Portfolio"
    assert body[0]["overall_risk_label"] == "low"
    assert body[0]["portfolio_value"] == 2500
    assert body[0]["news_count"] == 2


def test_fetch_portfolio_news_queries_each_ticker_and_deduplicates(monkeypatch) -> None:
    calls: list[tuple[list[str], int]] = []

    def fake_news(tickers: list[str], limit: int) -> list[dict]:
        calls.append((tickers, limit))
        ticker = tickers[0]
        return [
            {
                "title": f"{ticker} news",
                "url": "https://example.com/shared" if ticker == "BBB" else f"https://example.com/{ticker}",
                "summary": f"{ticker} summary",
                "source": "Example",
                "published_at": datetime.now(timezone.utc),
                "overall_sentiment_score": Decimal("0.1"),
                "overall_sentiment_label": "Neutral",
                "ticker_sentiment": [{"ticker": ticker}],
            },
            {
                "title": "shared",
                "url": "https://example.com/shared",
                "summary": "shared summary",
                "source": "Example",
                "published_at": datetime.now(timezone.utc),
                "overall_sentiment_score": Decimal("0.1"),
                "overall_sentiment_label": "Neutral",
                "ticker_sentiment": [{"ticker": ticker}],
            },
        ]

    class FakeProvider:
        name = "alpha_vantage"

        def get_news_sentiment(self, tickers: list[str], limit: int) -> list[dict]:
            return fake_news(tickers, limit)

    monkeypatch.setattr(news_fetcher, "get_market_data_provider", lambda: FakeProvider())

    with TestingSessionLocal() as db:
        articles, warnings = news_fetcher.fetch_portfolio_news(
            db,
            ["AAA", "BBB"],
            fetch_limit=7,
            max_age_days=10,
            min_articles_per_ticker=1,
        )

    assert warnings == []
    assert calls == [(["AAA"], 7), (["BBB"], 7)]
    assert [article["query_ticker"] for article in articles] == ["AAA", "AAA"]
    assert {article["url"] for article in articles} == {
        "https://example.com/AAA",
        "https://example.com/shared",
    }


def test_fetch_portfolio_news_reuses_fresh_cached_articles(monkeypatch) -> None:
    def fail_news(tickers: list[str], limit: int) -> list[dict]:
        raise AssertionError("fresh cached news should avoid Alpha Vantage")

    class FakeProvider:
        name = "alpha_vantage"

        def get_news_sentiment(self, tickers: list[str], limit: int) -> list[dict]:
            return fail_news(tickers, limit)

    monkeypatch.setattr(news_fetcher, "get_market_data_provider", lambda: FakeProvider())

    with TestingSessionLocal() as db:
        article = NewsArticle(
            provider="alpha_vantage",
            title="Cached AAA news",
            url="https://example.com/cached-aaa",
            summary="Cached summary",
            source="Example",
            published_at=datetime.now(timezone.utc),
            overall_sentiment_score=Decimal("0.2"),
            overall_sentiment_label="Somewhat-Bullish",
            fetched_at=datetime.now(timezone.utc),
        )
        db.add(article)
        db.flush()
        db.add(
            NewsArticleTicker(
                article_id=article.id,
                ticker="AAA",
                relevance_score=Decimal("0.9"),
                sentiment_score=Decimal("0.2"),
                sentiment_label="Somewhat-Bullish",
            )
        )
        db.commit()

        articles, warnings = news_fetcher.fetch_portfolio_news(
            db,
            ["AAA"],
            fetch_limit=7,
            max_age_days=10,
            min_articles_per_ticker=1,
        )

    assert warnings == []
    assert len(articles) == 1
    assert articles[0]["url"] == "https://example.com/cached-aaa"
    assert articles[0]["ticker_sentiment"][0]["ticker"] == "AAA"


def test_rank_news_caps_items_per_query_ticker() -> None:
    articles = [
        {
            "title": f"AAA news {index}",
            "url": f"https://example.com/aaa-{index}",
            "published_at": datetime.now(timezone.utc),
            "ticker_sentiment": [
                {
                    "ticker": "AAA",
                    "relevance_score": "1",
                    "ticker_sentiment_score": str(Decimal("0.3") - Decimal(index) / Decimal("100")),
                }
            ],
            "query_ticker": "AAA",
        }
        for index in range(5)
    ] + [
        {
            "title": "BBB news",
            "url": "https://example.com/bbb",
            "published_at": datetime.now(timezone.utc),
            "ticker_sentiment": [
                {
                    "ticker": "BBB",
                    "relevance_score": "1",
                    "ticker_sentiment_score": "0.3",
                }
            ],
            "query_ticker": "BBB",
        }
    ]

    ranked = rank_news(
        articles,
        {"AAA": Decimal("0.8"), "BBB": Decimal("0.2")},
        limit=6,
        max_per_ticker=3,
    )

    assert [item["query_ticker"] for item in ranked].count("AAA") == 3
    assert [item["query_ticker"] for item in ranked].count("BBB") == 1


def test_parse_ai_report_analysis_validates_structured_json() -> None:
    analysis = parse_ai_report_analysis(
        """
        {
          "executive_summary": {
            "summary": "The portfolio has moderate deterministic risk based on the supplied evidence.",
            "key_takeaways": ["Concentration matters.", "News evidence is available."],
            "risk_posture": "moderate",
            "data_limitations": []
          },
          "risk_driver_explanations": [
            {
              "driver_key": "largest_holding",
              "title": "Largest Holding Concentration",
              "severity": "moderate",
              "explanation": "The largest holding is a meaningful driver of portfolio risk.",
              "supporting_evidence": ["Largest holding concentration was supplied by the backend."]
            }
          ],
          "news_impact_explanations": [],
          "holding_notes": [
            {
              "ticker": "AAA",
              "note": "AAA is a meaningful holding based on the supplied report evidence.",
              "bull_case": "Positive context is supported by available holding evidence.",
              "bear_case": "Risk context should be monitored using the supplied metrics.",
              "key_risks": ["Concentration"],
              "monitoring_point": "Monitor the holding weight and recent return.",
              "evidence_used": ["holding_stats"]
            }
          ],
          "client_briefing": "This briefing summarizes the deterministic report evidence without investment advice.",
          "suggested_questions": ["What is driving risk?", "Which data is incomplete?"]
        }
        """
    )

    assert analysis.executive_summary.risk_posture == "moderate"
    assert analysis.risk_driver_explanations[0].driver_key == "largest_holding"
