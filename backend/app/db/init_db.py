from sqlalchemy import select

from app.db.session import Base, SessionLocal, engine
from app.models import Portfolio

_initialized = False


def ensure_database_initialized() -> None:
    global _initialized

    if _initialized:
        return

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        portfolio = db.scalar(select(Portfolio).limit(1))
        if portfolio is None:
            db.add(Portfolio(name="Demo Portfolio", base_currency="USD"))
            db.commit()

    _initialized = True
