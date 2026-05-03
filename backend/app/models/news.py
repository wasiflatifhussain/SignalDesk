from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, ForeignKey, JSON, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class NewsArticle(Base):
    __tablename__ = "news_articles"
    __table_args__ = (UniqueConstraint("provider", "url", name="uq_news_article_provider_url"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    provider: Mapped[str] = mapped_column(String(40), default="alpha_vantage", index=True)
    title: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    overall_sentiment_score: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    overall_sentiment_label: Mapped[str | None] = mapped_column(String(60), nullable=True)
    raw_response: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    tickers: Mapped[list["NewsArticleTicker"]] = relationship(
        back_populates="article",
        cascade="all, delete-orphan",
    )


class NewsArticleTicker(Base):
    __tablename__ = "news_article_tickers"
    __table_args__ = (UniqueConstraint("article_id", "ticker", name="uq_news_article_ticker"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("news_articles.id", ondelete="CASCADE"), index=True)
    ticker: Mapped[str] = mapped_column(String(12), index=True)
    relevance_score: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    sentiment_score: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    sentiment_label: Mapped[str | None] = mapped_column(String(60), nullable=True)
    raw_ticker_sentiment: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    article: Mapped[NewsArticle] = relationship(back_populates="tickers")
