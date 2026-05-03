from threading import Lock

from sqlalchemy import inspect, select, text

from app.core.config import get_settings
from app.db.session import Base, SessionLocal, engine
from app.models import Portfolio
from app.services.users import get_or_create_demo_user

_initialized = False
_init_lock = Lock()


def _ensure_portfolio_owner_column() -> None:
    inspector = inspect(engine)
    if not inspector.has_table("portfolios"):
        return

    columns = {column["name"] for column in inspector.get_columns("portfolios")}
    if "user_id" in columns:
        return

    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE portfolios ADD COLUMN user_id INTEGER"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_portfolios_user_id ON portfolios (user_id)"))


def ensure_database_initialized() -> None:
    global _initialized

    if _initialized:
        return

    with _init_lock:
        if _initialized:
            return

        Base.metadata.create_all(bind=engine)
        _ensure_portfolio_owner_column()

        with SessionLocal() as db:
            settings = get_settings()
            if not settings.auth_allow_demo_fallback:
                _initialized = True
                return

            demo_user = get_or_create_demo_user(db)

            db.execute(
                text("UPDATE portfolios SET user_id = :user_id WHERE user_id IS NULL"),
                {"user_id": demo_user.id},
            )
            db.commit()

            portfolio = db.scalar(select(Portfolio).where(Portfolio.user_id == demo_user.id).limit(1))
            if portfolio is None:
                db.add(
                    Portfolio(
                        user_id=demo_user.id,
                        name=settings.default_portfolio_name,
                        base_currency="USD",
                    )
                )
                db.commit()

        _initialized = True
